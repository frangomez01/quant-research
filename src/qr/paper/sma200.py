"""Paper trading de 014d/015a: SPY a 2× si el cierre ajustado > SMA200, si no a 0 (RESEARCH_LOG [015], [016]).

Igual que en el backtest: señal con el cierre de ayer (t) y ejecución al cierre de hoy (t+1) con una orden MOC.
Diferencia declarada: el backtest rehace 2× cada día; aquí solo se reajusta si el apalancamiento sale de
la banda [1,9, 2,1], para no pagar comisiones por cambios minúsculos.

Protecciones para órdenes (además de las de qr.broker.paper, que se reutilizan):
- Solo localhost, solo puertos paper y todas las cuentas DU...; si no, se desconecta.
- Solo SPY, solo órdenes MOC, y ninguna orden puede dejar un nocional mayor que MAX_LEV × NetLiq.
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from pathlib import Path

import pandas as pd
from ib_async import IB, Order, StartupFetch, Stock

from qr.broker.paper import check_accounts, check_endpoint
from qr.data.calendar import session_close
from qr.data.store import DATA_DIR

SYMBOL = "SPY"
LEVERAGE = 2.0
BAND = (1.9, 2.1)
MAX_LEV = 2.2
SMA_N = 200
CLIENT_ID = 21
ORDER_REF = "qr-sma200"
WINDOW = (30, 15)  # minutos antes del cierre: 15:30-15:45 ET, o 12:30-12:45 si cierra a las 13:00
JOURNAL = DATA_DIR / "paper" / "sma200_journal.csv"
FILLS = DATA_DIR / "paper" / "sma200_fills.csv"


class TradingGuardError(RuntimeError):
    """Una orden no cumple las protecciones."""


@dataclass
class Decision:
    date: str
    prev_close: float
    sma200: float
    signal: int
    target_lev: float
    netliq: float
    price: float
    pos_before: int
    lev_before: float
    target_qty: int
    order_qty: int


def signal_from_closes(closes: pd.Series, asof: pd.Timestamp, n: int = SMA_N) -> tuple[int, float, float]:
    """Señal con los cierres estrictamente anteriores a `asof` (fecha de ejecución, Nueva York)."""
    c = closes[closes.index < asof.normalize()].dropna()
    if len(c) < n:
        raise ValueError(f"solo hay {len(c)} cierres; hacen falta {n}")
    sma = float(c.iloc[-n:].mean())
    last = float(c.iloc[-1])
    return int(last > sma), last, sma


def decide(date: str, closes: pd.Series, netliq: float, price: float, position: int) -> Decision:
    sig, last, sma = signal_from_closes(closes, pd.Timestamp(date))
    if netliq <= 0 or price <= 0:
        raise TradingGuardError(f"NetLiq {netliq} o precio {price} no válidos: ¿cuenta paper sin saldo?")
    lev_before = position * price / netliq
    target_lev = LEVERAGE * sig
    target_qty = math.floor(target_lev * netliq / price)
    in_band = sig == 1 and BAND[0] <= lev_before <= BAND[1]
    order_qty = 0 if (in_band or target_qty == position) else target_qty - position
    return Decision(date, last, sma, sig, target_lev, netliq, price, position, lev_before, target_qty, order_qty)


def check_order(d: Decision) -> None:
    after = d.pos_before + d.order_qty
    if after < 0:
        raise TradingGuardError("la estrategia nunca está corta")
    if after * d.price > MAX_LEV * d.netliq:
        raise TradingGuardError(f"nocional tras la orden {after * d.price:,.0f} > {MAX_LEV}× NetLiq")


def in_window(now: pd.Timestamp, window: tuple[int, int] = WINDOW) -> bool:
    """¿Faltan entre 30 y 15 minutos para el cierre de hoy? Respeta festivos y cierres anticipados."""
    ny = now.tz_convert("America/New_York").tz_localize(None)
    close = session_close(ny)
    if close is None:
        return False
    end = ny.normalize() + pd.Timedelta(f"{close}:00")
    return bool(end - pd.Timedelta(minutes=window[0]) <= ny.floor("min") <= end - pd.Timedelta(minutes=window[1]))


def done_today(date: str, journal: Path = JOURNAL) -> bool:
    return journal.exists() and date in set(pd.read_csv(journal, usecols=["date"])["date"].astype(str))


def append_csv(row: dict, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame([row]).to_csv(path, mode="a", header=not path.exists(), index=False)


def _tag(t: str) -> str:
    return t.split("-", 1)[1] if t.startswith("$LEDGER-") else t


def netliq_usd(values: list[tuple[str, str, str]], eurusd: float | None = None) -> float:
    """NetLiq en USD a partir de (tag, currency, value) de accountValues.

    Acepta etiquetas con y sin el prefijo `$LEDGER-`. Si la base no es USD, usa ExchangeRate[USD]
    (unidades de base por 1 USD) o, si la cuenta no lo da y la base es EUR, la cotización `eurusd`.
    """
    nl = {c: float(v) for t, c, v in values if _tag(t) == "NetLiquidation" and c not in ("", "BASE")}
    if "USD" in nl:
        return nl["USD"]
    if len(nl) != 1:
        raise TradingGuardError(f"no se puede expresar NetLiq en USD: NetLiq {sorted(nl)}")
    (base, value), = nl.items()
    fx = {c: float(v) for t, c, v in values if _tag(t) == "ExchangeRate"}
    if fx.get("USD", 0) > 0:
        return value / fx["USD"]
    if base == "EUR" and eurusd and 0.5 < eurusd < 2.0:
        return value * eurusd
    raise TradingGuardError(f"no se puede expresar NetLiq en USD: base {base}, sin tipo de cambio válido")


def cash_by_currency(values: list[tuple[str, str, str]]) -> dict[str, float]:
    return {c: float(v) for t, c, v in values if _tag(t) == "CashBalance" and c not in ("", "BASE")}


def check_usd_funded(cash: dict[str, float], position: int, netliq_usd_value: float, eurusd: float | None) -> None:
    """Sin posición, el saldo debe estar en USD: con EUR, comprar 2× pide ~2× en USD y añade riesgo EUR/USD."""
    if position != 0:
        return
    if cash.get("USD", 0.0) < 0.5 * netliq_usd_value:
        raise TradingGuardError("el saldo paper sigue en EUR: conviértelo a USD (scripts/paper_fx_to_usd.py) antes de operar")


class PaperTrader:
    """Conexión con permiso de órdenes, limitada a paper, a SPY y a órdenes MOC."""

    def __init__(self, port: int = 4002, host: str = "127.0.0.1") -> None:
        check_endpoint(host, port)
        self.ib = IB()
        self.ib.connect(host, port, clientId=CLIENT_ID, timeout=15, readonly=False,
                        fetchFields=StartupFetch.POSITIONS | StartupFetch.ACCOUNT_UPDATES)
        try:
            check_accounts(self.ib.managedAccounts())
        except Exception:
            self.ib.disconnect()
            raise
        self.account = self.ib.managedAccounts()[0]
        self.contract = self.ib.qualifyContracts(Stock(SYMBOL, "SMART", "USD"))[0]

    def closes(self) -> pd.Series:
        bars = self.ib.reqHistoricalData(self.contract, endDateTime="", durationStr="2 Y",
                                         barSizeSetting="1 day", whatToShow="ADJUSTED_LAST", useRTH=True)
        return pd.Series({pd.Timestamp(b.date): b.close for b in bars}).sort_index()

    def values(self) -> list[tuple[str, str, str]]:
        return [(v.tag, v.currency, v.value) for v in self.ib.accountValues(self.account)]

    def eurusd(self) -> float | None:
        """Cotización EUR.USD reciente (tiempo real o retrasada); None si no hay ninguna válida."""
        from ib_async import Forex
        c = self.ib.qualifyContracts(Forex("EURUSD"))[0]
        self.ib.reqMarketDataType(4)
        t = self.ib.reqMktData(c, "", snapshot=True)
        self.ib.sleep(3)
        for x in (t.midpoint(), t.close):
            if x is not None and not math.isnan(x) and 0.5 < x < 2.0:
                return float(x)
        return None

    def netliq(self) -> float:
        """NetLiq en USD. Si la base es EUR, convierte con ExchangeRate de la cuenta o con EUR.USD."""
        vals = self.values()
        try:
            return netliq_usd(vals)
        except TradingGuardError:
            return netliq_usd(vals, self.eurusd())

    def position(self) -> int:
        return int(sum(p.position for p in self.ib.positions(self.account) if p.contract.symbol == SYMBOL))

    def price(self) -> float:
        self.ib.reqMarketDataType(4)
        t = self.ib.reqMktData(self.contract, "", snapshot=True)
        self.ib.sleep(3)
        for x in (t.last, t.marketPrice(), t.close):
            if x is not None and not math.isnan(x) and x > 0:
                return float(x)
        raise TradingGuardError("sin precio de SPY")

    def place_moc(self, d: Decision):
        check_order(d)
        o = Order(action="BUY" if d.order_qty > 0 else "SELL", totalQuantity=abs(d.order_qty),
                  orderType="MOC", tif="DAY", account=self.account, orderRef=ORDER_REF)
        return self.ib.placeOrder(self.contract, o)

    def record_fills(self, path: Path = FILLS) -> int:
        n = 0
        seen = set(pd.read_csv(path)["exec_id"]) if path.exists() else set()
        for f in self.ib.reqExecutions():
            if f.execution.orderRef == ORDER_REF and f.execution.execId not in seen:
                append_csv({"exec_id": f.execution.execId, "time": str(f.execution.time),
                            "side": f.execution.side, "shares": f.execution.shares,
                            "price": f.execution.price,
                            "commission": f.commissionReport.commission if f.commissionReport else None}, path)
                n += 1
        return n

    def disconnect(self) -> None:
        self.ib.disconnect()


def run_once(now: pd.Timestamp | None = None, dry_run: bool = False) -> Decision | None:
    now = now or pd.Timestamp.now(tz="UTC")
    date = str(now.tz_convert("America/New_York").date())
    if not dry_run and (not in_window(now) or done_today(date)):
        return None
    t = PaperTrader()
    try:
        t.record_fills()
        pos, nl = t.position(), t.netliq()
        check_usd_funded(cash_by_currency(t.values()), pos, nl, t.eurusd())
        d = decide(date, t.closes(), nl, t.price(), pos)
        row = asdict(d) | {"status": "dry_run" if dry_run else ("sin_orden" if d.order_qty == 0 else "enviada")}
        if d.order_qty and not dry_run:
            trade = t.place_moc(d)
            t.ib.sleep(2)
            row["status"] = trade.orderStatus.status
        if not dry_run:
            append_csv(row, JOURNAL)
        return d
    finally:
        t.disconnect()
