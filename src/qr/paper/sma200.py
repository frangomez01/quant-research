"""Paper trading del SMA200 2× con XS2D, un ETF europeo (RESEARCH_LOG [016], [038]).

La señal sale del cierre ajustado de SPY; se compra XS2D (S&P 500 2× diario, LSE, USD) porque IBKR no deja
a un minorista de la UE comprar SPY. XS2D ya lleva el 2× dentro: peso 1, sin margen y sin rebalanceo.
Señal con el último cierre de Nueva York anterior a hoy; ejecución poco antes del cierre de Londres.

Protecciones para órdenes (además de las de qr.broker.paper, que se reutilizan):
- Solo localhost, solo puertos paper y todas las cuentas DU...; si no, se desconecta.
- Solo XS2D (por conId), solo órdenes límite del día, nunca en corto y nunca más de CAPITAL_USD.
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from pathlib import Path

import pandas as pd
from ib_async import IB, Contract, Order, StartupFetch, Stock

from qr.broker.paper import check_accounts, check_endpoint
from qr.data.calendar import sessions
from qr.data.store import DATA_DIR

SIGNAL_SYMBOL = "SPY"
# SMART y no LSEETF: IB Gateway cancela las órdenes dirigidas a una bolsa concreta (error 10311)
ETF = {"conId": 79000389, "symbol": "XS2D", "exchange": "SMART", "currency": "USD"}
CAPITAL_USD = 10_000.0   # ~30 participaciones, un 10% de lo que XS2D negocia en Londres en un día flojo
LIMIT_SLIP = 0.005       # límite un 0,5% por encima del ask (o por debajo del bid): cruza, pero con tope
SMA_N = 200
CLIENT_ID = 21
ORDER_REF = "qr-sma200"
TZ = "Europe/London"
WINDOW = ("16:15", "16:28")  # Londres (17:15-17:28 en Madrid); la subasta de cierre empieza a las 16:30
FILL_WAIT_S = 90
DEAD = {"Inactive", "Cancelled", "ApiCancelled"}
JOURNAL = DATA_DIR / "paper" / "sma200_xs2d_journal.csv"
FILLS = DATA_DIR / "paper" / "sma200_xs2d_fills.csv"


class TradingGuardError(RuntimeError):
    """Una orden no cumple las protecciones."""


class OrderRejectedError(RuntimeError):
    """IBKR no aceptó la orden."""


@dataclass
class Decision:
    date: str
    signal_date: str
    spy_close: float
    sma200: float
    signal: int
    bid: float
    ask: float
    pos_before: int
    target_qty: int
    order_qty: int
    limit: float


def signal_from_closes(closes: pd.Series, asof: pd.Timestamp, n: int = SMA_N) -> tuple[int, float, float, str]:
    """Señal con los cierres estrictamente anteriores a `asof`. Falla si faltan cierres recientes."""
    asof = asof.normalize()
    c = closes[closes.index < asof].dropna()
    if len(c) < n:
        raise ValueError(f"solo hay {len(c)} cierres; hacen falta {n}")
    cal = sessions()
    missing = int(((cal > c.index[-1]) & (cal < asof)).sum())
    if missing > 1:  # se tolera uno: los cierres imprevistos de NYSE no están en el calendario
        raise ValueError(f"faltan {missing} cierres de SPY desde {c.index[-1].date()}: señal caducada")
    sma, last = float(c.iloc[-n:].mean()), float(c.iloc[-1])
    return int(last > sma), last, sma, str(c.index[-1].date())


def check_quote(bid: float, ask: float) -> None:
    if not 0 < bid <= ask < math.inf:  # también falla con NaN; IBKR da -1 con la bolsa cerrada
        raise TradingGuardError(f"bid/ask de {ETF['symbol']} no válido: {bid}/{ask}")


def tick_at(price: float, increments: list[tuple[float, float]]) -> float:
    """Tick válido a `price` según la regla de mercado de IBKR: [(desde_precio, incremento), ...]."""
    return next(inc for low, inc in sorted(increments, reverse=True) if price >= low)


def limit_price(price: float, buy: bool, tick: float) -> float:
    """Límite LIMIT_SLIP peor que `price`, redondeado al tick hacia el lado que cruza el mercado."""
    raw = price * (1 + LIMIT_SLIP if buy else 1 - LIMIT_SLIP) / tick
    return round((math.ceil(raw - 1e-9) if buy else math.floor(raw + 1e-9)) * tick, 6)


def decide(date: str, closes: pd.Series, bid: float, ask: float, position: int, tick: float = 0.01,
           capital: float = CAPITAL_USD) -> Decision:
    """Solo opera al cambiar la señal: con 1 y sin posición compra; con 0 y posición vende todo."""
    sig, last, sma, sig_date = signal_from_closes(closes, pd.Timestamp(date))
    check_quote(bid, ask)
    if sig == 0:
        target = 0
    elif position > 0:
        target = position
    else:
        target = math.floor(capital / limit_price(ask, True, tick))
    qty = target - position
    limit = limit_price(ask if qty > 0 else bid, qty > 0, tick) if qty else 0.0
    return Decision(date, sig_date, last, sma, sig, bid, ask, position, target, qty, limit)


def check_order(d: Decision, usd_cash: float, capital: float = CAPITAL_USD) -> None:
    if d.pos_before + d.order_qty < 0:
        raise TradingGuardError("la estrategia nunca está corta")
    if d.order_qty > 0:
        cost = d.order_qty * d.limit
        if cost > capital:
            raise TradingGuardError(f"orden de {cost:,.0f} USD > capital asignado {capital:,.0f}")
        if cost > usd_cash:
            raise TradingGuardError(f"orden de {cost:,.0f} USD > efectivo en USD {usd_cash:,.0f}: usaría margen")


def in_window(now: pd.Timestamp, start: str = WINDOW[0], end: str = WINDOW[1]) -> bool:
    """Hora de Londres. Los festivos y medias sesiones los decide is_open con el horario de IBKR."""
    lon = now.tz_convert(TZ)
    return bool(lon.weekday() < 5 and start <= lon.strftime("%H:%M") <= end)


def is_open(hours: str, tz: str, now: pd.Timestamp) -> bool:
    """¿Está `now` dentro de liquidHours de IBKR? Formato '20261229:0800-20261229:1650;20261225:CLOSED'."""
    t = now.tz_convert(tz).tz_localize(None)
    for part in filter(None, hours.split(";")):
        if "CLOSED" in part or "-" not in part:
            continue
        a, b = (pd.to_datetime(x, format="%Y%m%d:%H%M") for x in part.split("-"))
        if a <= t < b:
            return True
    return False


def journal_row(date: str, journal: Path = JOURNAL) -> dict | None:
    if not journal.exists():
        return None
    df = pd.read_csv(journal, dtype={"date": str})
    df = df[df["date"] == date]
    return None if df.empty else df.iloc[-1].to_dict()


def append_csv(row: dict, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame([row])
    if path.exists():  # por nombre de columna: el diario sobrevive a cambios de formato
        df = pd.concat([pd.read_csv(path, dtype=str), df.astype(str)], ignore_index=True)
    df.to_csv(path, index=False)


def usd_cash(values: list[tuple[str, str, str]]) -> float:
    """Efectivo en USD a partir de (tag, currency, value); acepta el prefijo `$LEDGER-`."""
    for t, c, v in values:
        if t.removeprefix("$LEDGER-") == "CashBalance" and c == "USD":
            return float(v)
    return 0.0


def new_fills(fills, seen: set[str]) -> tuple[list[dict], int]:
    """Filas nuevas con comisión y cuántas quedan pendientes de ella (se reintentan en la pasada siguiente)."""
    rows, pending = [], 0
    for f in fills:
        e, cr = f.execution, f.commissionReport
        if e.orderRef != ORDER_REF or e.execId in seen:
            continue
        if cr is None or not cr.execId:
            pending += 1
            continue
        rows.append({"exec_id": e.execId, "time": str(e.time), "side": e.side, "shares": e.shares,
                     "price": e.price, "commission": cr.commission, "currency": cr.currency})
    return rows, pending


class PaperTrader:
    """Conexión con permiso de órdenes, limitada a paper, a XS2D y a órdenes límite."""

    def __init__(self, port: int = 4002, host: str = "127.0.0.1") -> None:
        check_endpoint(host, port)
        self.ib = IB()
        self.ib.connect(host, port, clientId=CLIENT_ID, timeout=15, readonly=False,
                        fetchFields=StartupFetch.POSITIONS | StartupFetch.ACCOUNT_UPDATES)
        try:
            check_accounts(self.ib.managedAccounts())
            self.account = self.ib.managedAccounts()[0]
            (self.spy,) = self.ib.qualifyContracts(Stock(SIGNAL_SYMBOL, "SMART", "USD"))
            self.details = self.ib.reqContractDetails(Contract(conId=ETF["conId"], exchange=ETF["exchange"]))[0]
            self.etf = self.details.contract
            if (self.etf.symbol, self.etf.currency) != (ETF["symbol"], ETF["currency"]):
                raise TradingGuardError(f"contrato inesperado: {self.etf.symbol} {self.etf.currency}")
        except Exception:
            self.ib.disconnect()
            raise

    def closes(self) -> pd.Series:
        bars = self.ib.reqHistoricalData(self.spy, endDateTime="", durationStr="2 Y",
                                         barSizeSetting="1 day", whatToShow="ADJUSTED_LAST", useRTH=True)
        return pd.Series({pd.Timestamp(b.date): b.close for b in bars}).sort_index()

    def is_open(self, now: pd.Timestamp) -> bool:
        return is_open(self.details.liquidHours, self.details.timeZoneId, now)

    def tick(self, price: float) -> float:
        rules = dict(zip(self.details.validExchanges.split(","), self.details.marketRuleIds.split(","), strict=False))
        inc = self.ib.reqMarketRule(int(rules[ETF["exchange"]]))
        return tick_at(price, [(x.lowEdge, x.increment) for x in inc])

    def usd_cash(self) -> float:
        return usd_cash([(v.tag, v.currency, v.value) for v in self.ib.accountValues(self.account)])

    def position(self) -> int:
        return int(sum(p.position for p in self.ib.positions(self.account) if p.contract.conId == ETF["conId"]))

    def quote(self) -> tuple[float, float]:
        """Bid y ask (retrasados 15 min sin suscripción). El último precio no sirve: puede ser de hace horas."""
        self.ib.reqMarketDataType(4)
        t = self.ib.reqMktData(self.etf, "", snapshot=False)
        for _ in range(20):
            self.ib.sleep(1)
            if t.bid > 0 and t.ask > 0:
                break
        self.ib.cancelMktData(self.etf)
        check_quote(t.bid, t.ask)
        return float(t.bid), float(t.ask)

    def place(self, d: Decision):
        """Envía la orden y espera a que se ejecute, la rechacen o pase FILL_WAIT_S."""
        check_order(d, self.usd_cash())
        o = Order(action="BUY" if d.order_qty > 0 else "SELL", totalQuantity=abs(d.order_qty), orderType="LMT",
                  lmtPrice=d.limit, tif="DAY", account=self.account, orderRef=ORDER_REF)
        trade = self.ib.placeOrder(self.etf, o)
        for _ in range(FILL_WAIT_S):
            self.ib.sleep(1)
            if trade.orderStatus.status in DEAD or trade.isDone():
                break
        return trade

    def record_fills(self, path: Path = FILLS) -> tuple[int, int]:
        """IBKR solo devuelve las ejecuciones del día: hay que llamarlo el mismo día de la orden."""
        seen = set(pd.read_csv(path)["exec_id"]) if path.exists() else set()
        fills = self.ib.reqExecutions()
        self.ib.sleep(3)  # la comisión llega después de la ejecución
        rows, pending = new_fills(fills, seen)
        for r in rows:
            append_csv(r, path)
        return len(rows), pending

    def disconnect(self) -> None:
        self.ib.disconnect()


def order_messages(trade) -> str:
    return " | ".join(e.message for e in trade.log if e.message)


def run_once(now: pd.Timestamp | None = None, dry_run: bool = False) -> dict | None:
    """En la ventana decide y opera una vez al día; después solo registra las ejecuciones de hoy."""
    now = now or pd.Timestamp.now(tz="UTC")
    date = str(now.tz_convert(TZ).date())
    done = journal_row(date)
    if not dry_run and done is not None:
        if not done["order_qty"]:
            return None
        t = PaperTrader()
        try:
            n, pending = t.record_fills()
        finally:
            t.disconnect()
        return {"date": date, "ejecuciones_nuevas": n, "sin_comision": pending}
    if not dry_run and not in_window(now):
        return None
    t = PaperTrader()
    try:
        if not dry_run and not t.is_open(now):
            return {"date": date, "status": "londres_cerrada"}
        bid, ask = t.quote()
        d = decide(date, t.closes(), bid, ask, t.position(), t.tick(ask))
        row = asdict(d) | {"status": "dry_run" if dry_run else "sin_orden", "filled": 0, "avg_price": 0.0,
                           "message": ""}
        if dry_run:
            return row
        trade = None
        if d.order_qty:
            trade = t.place(d)
            row |= {"status": trade.orderStatus.status, "filled": trade.orderStatus.filled,
                    "avg_price": trade.orderStatus.avgFillPrice, "message": order_messages(trade)}
        append_csv(row, JOURNAL)
        if trade is not None:
            t.record_fills()
            if row["status"] in DEAD:
                raise OrderRejectedError(f"{row['status']}: {row['message'] or 'sin motivo'}")
        return row
    finally:
        t.disconnect()
