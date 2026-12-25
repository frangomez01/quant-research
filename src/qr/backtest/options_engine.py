"""Motor de backtest de estrategias de opciones definidas como lista de patas ([038], fase 3).

Tiempo (igual que en `engine`): la señal usa el cierre de t y se ejecuta con las cotizaciones de t+1.
- El vencimiento y los strikes se eligen con la cadena de t. El número de contratos se calcula al ejecutar,
  con el débito que se paga, para que la pérdida máxima nunca pase del límite.
- El cierre por plazo se conoce de antemano: se ordena la víspera de la primera sesión con dte <= límite.
- Se compra al ask y se vende al bid, también al valorar la posición cada día (valor de liquidación).
- Todas las patas se ejecutan el mismo día. Si a alguna le falta la cotización que necesita, se espera a la
  siguiente sesión en que estén todas y se registra. Nunca se inventa un precio.
- Una horquilla ancha NO es una cotización ausente: se paga. Sí lo son las que violan el no arbitraje.
- Dividendos: si dos sesiones antes de la fecha ex hay una call vendida dentro de dinero con valor temporal
  (medio - intrínseco) menor que el dividendo, se cierra en la víspera. Si la condición solo aparece en la
  víspera ya no hay tiempo: se supone la asignación y se paga el dividendo.
- Put vendida dentro de dinero cuyo valor temporal (medio - intrínseco) no llega al interés del strike hasta
  el vencimiento: a quien la compró le conviene ejercer. Se cierra en la sesión siguiente.
- Con `sell_worthless_at_zero`, una pata comprada sin bid se da por vendida a 0 $ y sin comisión. Sin esa
  opción se espera a que haya bid.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

BAD = 1 | 4 | 16 | 32  # sesión inválida, cruzada, y las dos de arbitraje (qr.options.spy_eod.REASONS)


class LockedSample(RuntimeError):
    """Se ha pedido una muestra que aún no está abierta."""


@dataclass(frozen=True)
class Leg:
    type: str                     # "call" | "put"
    side: int                     # +1 comprada, -1 vendida
    dte: tuple[int, int, int]     # mínimo, objetivo, máximo
    moneyness: float | None = None
    delta: float | None = None
    ratio: int = 1

    def __post_init__(self):
        if (self.moneyness is None) == (self.delta is None):
            raise ValueError("cada pata necesita `moneyness` o `delta`, no ambos")
        if self.type not in ("call", "put") or self.side not in (1, -1):
            raise ValueError("pata mal definida")


@dataclass(frozen=True)
class Costs:
    comision: float = 0.65
    comision_prima_baja: tuple = ()
    minimo_por_orden: float = 1.0
    tasas_por_contrato: float = 0.0
    tasa_sec_venta: float = 0.0
    acciones_bps: float = 0.0

    def order(self, premium: float, n: int, sell: bool, mult: int = 100) -> float:
        """Coste de una pata: comisión con mínimo por orden, más tasas."""
        if sell and premium == 0:  # nadie la compra: se deja vencer
            return 0.0
        rate = next((c for x, c in sorted(self.comision_prima_baja) if premium < x), self.comision)
        return (max(self.minimo_por_orden, rate * n) + self.tasas_por_contrato * n
                + (self.tasa_sec_venta * premium * n * mult if sell else 0.0))


@dataclass(frozen=True)
class Rules:
    legs: tuple[Leg, ...]
    profit_frac: float | None = 0.5
    exit_dte: int = 7
    risk: float = 0.02
    capital: float = 100_000.0
    mult: int = 100
    price: str = "bid_ask"
    max_wait: int = 5
    entry: str = "primer_dia_mes"          # o "vencimiento_mensual": a `dte` objetivo del tercer viernes
    sell_worthless_at_zero: bool = False
    costs: Costs = field(default_factory=Costs)

    @classmethod
    def from_config(cls, c: dict, **over) -> Rules:
        e, k = c["estrategia"], dict(c["costes"])
        k["comision_prima_baja"] = tuple(map(tuple, k["comision_prima_baja"]))
        legs = tuple(Leg(p["tipo"], p["lado"], tuple(p["dte"]), p.get("moneyness"), p.get("delta"), p.get("ratio", 1))
                     for p in e["patas"])
        kw = {"legs": legs, "profit_frac": e["salida"]["fraccion_beneficio_max"], "exit_dte": e["salida"]["dte"],
              "risk": e["riesgo_por_operacion"], "capital": float(c["cuenta"]["capital_inicial"]),
              "mult": c["cuenta"]["multiplicador"], "price": c["ejecucion"]["precio"],
              "max_wait": c["ejecucion"]["max_espera_entrada"], "entry": e["entrada"],
              "sell_worthless_at_zero": c["ejecucion"].get("sin_bid_a_cero", False), "costs": Costs(**k)}
        return cls(**{**kw, **over})


def payoff_extremes(legs, strikes, cost: float) -> tuple[float, float]:
    """(beneficio máximo, pérdida máxima) por unidad al vencimiento de una combinación con un solo vencimiento.

    El pago es lineal a trozos: los extremos están en S = 0, en los strikes o en el infinito.
    """
    def pay(s):
        return sum(g.side * g.ratio * max(s - k if g.type == "call" else k - s, 0.0)
                   for g, k in zip(legs, strikes, strict=True)) - cost
    v = [pay(s) for s in (0.0, *strikes)]
    slope = sum(g.side * g.ratio for g in legs if g.type == "call")
    return (np.inf if slope > 0 else max(v)), (np.inf if slope < 0 else -min(v))


class Market:
    """Cadenas y subyacente de una muestra, con acceso por día y por contrato."""

    def __init__(self, chains: pd.DataFrame, und: pd.DataFrame):
        """chains: d, expiration, last_trade, dte, strike, type, bid, ask, motivos, delta. und: índice d; close, div, r."""
        self.und = und.sort_index()
        self.days = self.und.index
        self._c = chains.sort_values(["d", "expiration", "type", "strike"], ignore_index=True)
        self._by_day = self._c.groupby("d", sort=False).indices
        self._quotes: dict = {}

    @classmethod
    def load(cls, folder: Path, start: str, end: str, types=("call", "put"), max_dte: int = 60) -> Market:
        con = duckdb.connect()
        con.execute("set memory_limit = '6GB'")
        ts = ", ".join(f"'{t}'" for t in types)
        c = con.sql(f"""
            select c.d, c.expiration, c.last_trade, c.dte, c.strike, c.type, c.bid, c.ask, c.motivos, iv.delta
            from read_parquet('{folder}/chains/*/*.parquet') c
            left join read_parquet('{folder}/iv/*.parquet') iv using (d, expiration, type, strike)
            where c.d between '{start}' and '{end}' and c.type in ({ts}) and c.dte <= {max_dte}
                  and c.spot is not null""").df()
        u = con.sql(f"""select d, close, adj_close, div, r from read_parquet('{folder}/und.parquet')
                        where d between '{start}' and '{end}' order by d""").df()
        for col in ("d", "expiration", "last_trade"):
            c[col] = pd.to_datetime(c[col])
        u["d"] = pd.to_datetime(u["d"])
        return cls(c, u.set_index("d"))

    def chain(self, d) -> pd.DataFrame | None:
        ix = self._by_day.get(d)
        return None if ix is None else self._c.iloc[ix]

    def quote(self, d, key) -> dict | None:
        """Cotización de un contrato (vencimiento, tipo, strike) en d, o None si no existe."""
        if (d, key) not in self._quotes:
            c = self.chain(d)
            if c is not None:
                c = c[(c["expiration"] == key[0]) & (c["type"] == key[1]) & (c["strike"] == key[2])]
            self._quotes[d, key] = None if c is None or c.empty else c.iloc[0].to_dict()
        return self._quotes[d, key]


def open_sample(cfg: dict, name: str) -> tuple[str, str]:
    """Fechas de una muestra, o LockedSample si no está abierta en la configuración."""
    if name not in cfg["muestras_abiertas"]:
        raise LockedSample(f"la muestra '{name}' está bloqueada en la configuración")
    a, b = cfg["muestras"][name]
    return str(a), str(b)


@dataclass
class Position:
    keys: list[tuple]
    last_trade: pd.Timestamp
    n: int
    debit: float            # por unidad, al precio ejecutado
    max_profit: float
    max_loss: float
    rec: dict
    mark: float = 0.0       # último valor de liquidación por unidad


@dataclass
class OptionsResult:
    equity: pd.Series
    trades: pd.DataFrame
    months: pd.DataFrame    # qué pasó en cada fecha de entrada
    events: pd.DataFrame    # cotizaciones que faltan, esperas y asignaciones
    delta: pd.Series        # exposición: delta de la posición en $ / capital
    rf: pd.Series

    @property
    def returns(self) -> pd.Series:
        return self.equity.pct_change().iloc[1:]


def monthly_schedule(days: pd.DatetimeIndex, target: int) -> dict:
    """{sesión de señal: último día operable} para cada vencimiento mensual (tercer viernes) de la muestra.

    La señal es la sesión más cercana a `target` días; si empatan, la más próxima al vencimiento. Es calendario:
    se conoce de antemano. Se omiten los vencimientos cuya señal cae antes de la muestra o que vencen después.
    """
    out = {}
    for m in pd.period_range(days[0], days[-1], freq="M"):
        first = m.to_timestamp()
        friday = first + pd.Timedelta(days=(4 - first.weekday()) % 7 + 14)
        last = days[days <= friday]
        if friday > days[-1] or last.empty or (friday - last[-1]).days > 4:
            continue
        ideal = last[-1] - pd.Timedelta(days=target)
        if ideal < days[0]:
            continue
        gap = np.abs((days - ideal).days)
        out[days[np.flatnonzero(gap == gap.min())[-1]]] = last[-1]
    return out


def select_legs(chain: pd.DataFrame, spot: float, legs) -> list[tuple] | str:
    """Contratos (vencimiento, tipo, strike) para cada pata con la cadena de t, o el motivo de que no los haya."""
    ok = chain[chain["motivos"] == 0]
    keys, last = [], []
    for g in legs:
        lo, target, hi = g.dte
        c = ok[(ok["type"] == g.type) & ok["dte"].between(lo, hi)]
        if c.empty:
            return "sin_vencimiento"
        gap = (c["dte"] - target).abs()
        c = c[gap == gap.min()]
        c = c[c["dte"] == c["dte"].min()]  # empate: el más corto
        c = c[c["expiration"] == c["expiration"].min()]
        x = (c["strike"] / spot - 1 - g.moneyness).abs() if g.moneyness is not None else (c["delta"] - g.delta).abs()
        if x.isna().all():
            return "sin_delta"
        row = c.loc[x.idxmin()]
        keys.append((row["expiration"], g.type, float(row["strike"])))
        last.append(row["last_trade"])
    if len(set(keys)) < len(keys):
        return "patas_iguales"
    return [(*k, lt) for k, lt in zip(keys, last, strict=True)]


def _fill(mkt: Market, d, keys, legs, opening: bool, price: str, zero: bool = False):
    """Precio de cada pata si todas se pueden ejecutar hoy; si no, None. Devuelve (precios, medios)."""
    px, mid = [], []
    for k, g in zip(keys, legs, strict=True):
        q = mkt.quote(d, k)
        if q is None or int(q["motivos"]) & BAD:
            return None
        buy = (g.side > 0) == opening
        bid, ask = float(q["bid"]), float(q["ask"])
        if not ask > 0 or (not buy and not bid > 0 and not (zero and not opening)):
            return None
        bid = max(bid, 0.0)
        m = (bid + ask) / 2
        px.append(m if price == "medio" else (ask if buy else bid))
        mid.append(m)
    return px, mid


def _net(legs, px) -> float:
    return sum(g.side * g.ratio * p for g, p in zip(legs, px, strict=True))


def run_options(mkt: Market, rules: Rules) -> OptionsResult:
    R, C, days = rules, rules.costs, mkt.days
    legs, close = R.legs, mkt.und["close"]
    exdiv = mkt.und.loc[mkt.und["div"] > 0, "div"]
    cash, pos, entry, exit_why, assigned = R.capital, None, None, None, False
    eq, dl, rf, trades, months, events = [], [], [], [], [], []
    if R.entry not in ("primer_dia_mes", "vencimiento_mensual"):
        raise ValueError(f"entrada desconocida: {R.entry}")
    schedule = monthly_schedule(days, legs[0].dte[1]) if R.entry == "vencimiento_mensual" else None

    def commissions(px, n, opening):
        return sum(C.order(p, n * g.ratio, (g.side > 0) != opening, R.mult) for g, p in zip(legs, px, strict=True))

    def close_trade(d, value, fees, why, mid_value):
        nonlocal cash, pos
        cash += value * R.mult * pos.n - fees
        rec = pos.rec
        pnl = (value - pos.debit) * R.mult * pos.n - fees - rec["costes_entrada"]
        rec.update(salida=d, motivo=why, valor_salida=value, valor_salida_medio=mid_value, costes_salida=fees,
                   pnl=pnl, retorno_riesgo=pnl / rec["riesgo"], retorno_capital=pnl / rec["capital"])
        trades.append(rec)
        pos = None

    for i, d in enumerate(days):
        spot = float(close.iloc[i])
        rate = 0.0
        if i:
            rate = float(mkt.und["r"].iloc[i - 1]) * (d - days[i - 1]).days / 365
            cash *= 1 + rate
        rf.append(rate)

        # 1. asignación sufrida en la víspera de la fecha ex: se vendieron acciones a K y se debe el dividendo
        if pos is not None and assigned:
            f = _fill(mkt, d, pos.keys, legs, False, R.price, R.sell_worthless_at_zero)
            if f is None:
                events.append((d, "falta_cotizacion_salida", str(pos.keys)))
            else:
                px, mid = list(f[0]), list(f[1])
                fees = 0.0
                for j, (k, g) in enumerate(zip(pos.keys, legs, strict=True)):
                    if g.side < 0 and g.type == "call":
                        px[j] = mid[j] = spot * (1 + C.acciones_bps / 1e4) - k[2] + pos.rec["dividendo"]
                    else:
                        fees += C.order(px[j], pos.n * g.ratio, g.side > 0, R.mult)
                close_trade(d, _net(legs, px), fees, "asignacion", _net(legs, mid))
                assigned, exit_why = False, None

        # 2. salida ordenada ayer (o antes, si faltaban cotizaciones)
        if pos is not None and exit_why:
            f = _fill(mkt, d, pos.keys, legs, False, R.price, R.sell_worthless_at_zero)
            if f is not None:
                close_trade(d, _net(legs, f[0]), commissions(f[0], pos.n, False), exit_why, _net(legs, f[1]))
                exit_why = None
            else:
                events.append((d, "falta_cotizacion_salida", str(pos.keys)))
                if d >= pos.last_trade:  # último recurso: liquidación al vencimiento por valor intrínseco
                    v = [max(spot - k[2] if k[1] == "call" else k[2] - spot, 0.0) for k in pos.keys]
                    close_trade(d, _net(legs, v), 0.0, "vencimiento", _net(legs, v))
                    exit_why = None

        # 3. entrada ordenada ayer
        if entry is not None:
            f = _fill(mkt, d, entry["keys"], legs, True, R.price)
            if f is None:
                entry["wait"] += 1
                events.append((d, "falta_cotizacion_entrada", str(entry["keys"])))
                if entry["wait"] >= R.max_wait:
                    months.append((entry["signal"], "sin_cotizacion"))
                    entry = None
            else:
                strikes = [k[2] for k in entry["keys"]]
                debit = _net(legs, f[0])
                best, worst = payoff_extremes(legs, strikes, debit)
                n = 0
                if best > 0 and 0 < worst < np.inf:
                    budget = R.risk * cash
                    n = int(budget // (worst * R.mult))
                    # las comisiones de ida y vuelta también cuentan como riesgo
                    while n > 0 and n * worst * R.mult + 2 * commissions(f[0], n, True) > budget:
                        n -= 1
                if best <= 0:
                    months.append((entry["signal"], "sin_beneficio_posible"))
                elif n == 0:
                    months.append((entry["signal"], "capital_insuficiente"))
                else:
                    fees = commissions(f[0], n, True)
                    rec = {"senal": entry["signal"], "entrada": d, "vencimiento": entry["last"], "contratos": n,
                           "strikes": strikes, "spot_entrada": spot, "debito": debit, "debito_medio": _net(legs, f[1]),
                           "beneficio_max": best, "perdida_max": worst, "costes_entrada": fees, "capital": cash,
                           "riesgo": n * worst * R.mult + 2 * fees, "dividendo": 0.0}
                    cash -= debit * R.mult * n + fees
                    pos = Position(entry["keys"], entry["last"], n, debit, best, worst, rec)
                    months.append((entry["signal"], "opera"))
                entry = None

        # 4. valoración a precios de liquidación
        delta = 0.0
        if pos is not None:
            f = _fill(mkt, d, pos.keys, legs, False, R.price, R.sell_worthless_at_zero)
            if f is None:
                events.append((d, "sin_valoracion", str(pos.keys)))
            else:
                pos.mark = _net(legs, f[0])
            dd = []
            for k, g in zip(pos.keys, legs, strict=True):
                q = mkt.quote(d, k)
                x = np.nan if q is None else q["delta"]
                if R.sell_worthless_at_zero and g.side > 0 and q is not None and not q["bid"] > 0:
                    x = 0.0  # sin bid no hay IV, y vale casi nada
                dd.append(x)
            if np.isfinite(dd).all():
                delta = sum(g.side * g.ratio * x for g, x in zip(legs, dd, strict=True)) * R.mult * pos.n * spot
            else:
                delta = np.nan
        eq.append(cash + (pos.mark * R.mult * pos.n if pos else 0.0))
        dl.append(delta / eq[-1])

        # 5. señales de salida con datos de hoy
        nx = days[i + 1] if i + 1 < len(days) else None
        if pos is not None and nx is not None:
            nx2 = days[i + 2] if i + 2 < len(days) else None
            for ex, last_chance in ((nx2, True), (nx, False)):
                if ex is None or ex not in exdiv.index or ex > pos.last_trade:
                    continue
                D = float(exdiv[ex])
                for k, g in zip(pos.keys, legs, strict=True):
                    q = mkt.quote(d, k)
                    if g.side < 0 and g.type == "call" and spot > k[2] and q is not None \
                            and (q["bid"] + q["ask"]) / 2 - (spot - k[2]) < D:
                        if last_chance:
                            exit_why = exit_why or "dividendo"
                        else:
                            assigned, pos.rec["dividendo"] = True, D
                            events.append((d, "asignacion", str(k)))
            if not exit_why and not assigned:
                carry = np.expm1(float(mkt.und["r"].iloc[i]) * (pos.last_trade - d).days / 365)
                for k, g in zip(pos.keys, legs, strict=True):
                    q = mkt.quote(d, k)
                    if g.side < 0 and g.type == "put" and spot < k[2] and q is not None \
                            and not int(q["motivos"]) & BAD and (q["bid"] + q["ask"]) / 2 - (k[2] - spot) < k[2] * carry:
                        exit_why = "ejercicio_put"
            if not exit_why and not assigned:
                if (pos.last_trade - nx).days <= R.exit_dte:
                    exit_why = "plazo"
                elif R.profit_frac is not None and f is not None and np.isfinite(pos.max_profit) \
                        and pos.mark - pos.debit >= R.profit_frac * pos.max_profit - 1e-9:
                    exit_why = "beneficio"

        # 6. señal de entrada: primera sesión del mes, o a plazo fijo del vencimiento mensual
        if (d in schedule) if schedule is not None else (i == 0 or d.month != days[i - 1].month):
            chain = mkt.chain(d)
            if chain is not None and schedule is not None:
                chain = chain[chain["last_trade"] == schedule[d]]
            if pos is not None or entry is not None:
                months.append((d, "posicion_abierta"))
            elif chain is None:
                months.append((d, "sin_cadena"))
            elif nx is not None:
                s = select_legs(chain, spot, legs)
                if isinstance(s, str):
                    months.append((d, s))
                else:
                    entry = {"signal": d, "keys": [k[:3] for k in s], "last": min(k[3] for k in s), "wait": 0}

    if pos is not None:  # fin de la muestra: se liquida al último valor
        close_trade(days[-1], pos.mark, 0.0, "fin_de_muestra", pos.mark)
    ix = pd.DatetimeIndex(days)
    return OptionsResult(pd.Series(eq, ix, name="equity"), pd.DataFrame(trades),
                         pd.DataFrame(months, columns=["fecha", "resultado"]),
                         pd.DataFrame(events, columns=["fecha", "evento", "detalle"]),
                         pd.Series(dl, ix, name="delta"), pd.Series(rf, ix, name="rf"))
