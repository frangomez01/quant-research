"""Cadenas de opciones propias desde IBKR.

Cada captura es un parquet inmutable en data/raw/options/ibkr/<SÍMBOLO>/<AAAAMMDDTHHMMSSZ>.parquet,
con hora UTC. Se guardan bid y ask, sin mid. `market_data_type` dice qué es cada fila:
1 = tiempo real, 2 = congelado, 3 = retrasado, 4 = retrasado y congelado.
Las filas sin cotización se guardan con NaN: no se inventan precios.
"""
from __future__ import annotations

import math
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd
from ib_async import IB, Contract, Option, Stock, Ticker

from qr.data.calendar import sessions
from qr.data.store import DATA_DIR

DELAYED_FROZEN = 4  # IBKR da el mejor tipo disponible: tiempo real si hay permiso, si no retrasado
BATCH = 40          # por debajo del límite habitual de ~100 líneas simultáneas


def price(x: float | None) -> float:
    """IBKR usa -1 (o vacío) para 'sin cotización'. Un bid de 0 sí es válido."""
    if x is None or not math.isfinite(x) or x < 0:
        return math.nan
    return float(x)


def spot(t: Ticker) -> float:
    """Referencia para elegir strikes: mid si hay bid/ask, si no último, si no cierre previo."""
    bid, ask = price(t.bid), price(t.ask)
    if bid > 0 and ask > 0:
        return (bid + ask) / 2
    for x in (price(t.last), price(t.close)):
        if x > 0:
            return x
    return math.nan


def monthly_expirations(expirations: list[str], asof: str, max_days: int = 65) -> list[str]:
    """Mensuales estándar (tercer viernes, o la sesión anterior si es festivo) a 1..max_days días."""
    day = pd.Timestamp(asof)
    cal = sessions()
    out = []
    for m in pd.period_range(day, day + pd.Timedelta(days=max_days), freq="M"):
        third_friday = pd.offsets.WeekOfMonth(week=2, weekday=4).rollforward(m.start_time)
        e = cal[cal.searchsorted(third_friday, side="right") - 1]
        if 1 <= (e - day).days <= max_days and e.strftime("%Y%m%d") in expirations:
            out.append(e.strftime("%Y%m%d"))
    return out


def select_strikes(strikes: list[float], ref: float, width: float) -> list[float]:
    """Strikes a ±width (fracción) del precio de referencia."""
    return sorted(k for k in strikes if abs(k - ref) <= width * ref + 1e-9)


def quote_row(t: Ticker, und: Ticker, ts: datetime) -> dict:
    c, g = t.contract, t.modelGreeks
    greek = (lambda f: getattr(g, f) if g and getattr(g, f) is not None else math.nan)
    return {
        "ts_utc": ts, "quote_time": t.time, "symbol": c.symbol, "con_id": c.conId,
        "expiration": pd.Timestamp(c.lastTradeDateOrContractMonth[:8]), "strike": float(c.strike),
        "right": c.right, "multiplier": float(c.multiplier or 100), "bid": price(t.bid), "ask": price(t.ask),
        "bid_size": price(t.bidSize), "ask_size": price(t.askSize), "last": price(t.last),
        "close": price(t.close), "volume": price(t.volume), "underlying_ref": spot(und),
        "und_bid": price(und.bid), "und_ask": price(und.ask),
        "ib_iv": greek("impliedVol"), "ib_delta": greek("delta"), "ib_und_price": greek("undPrice"),
        "market_data_type": t.marketDataType,
    }


def fetch_spot(ib: IB, symbol: str = "SPY") -> tuple[Contract, Ticker]:
    ib.reqMarketDataType(DELAYED_FROZEN)
    (und,) = ib.qualifyContracts(Stock(symbol, "SMART", "USD"))
    if und is None:
        raise LookupError(f"IBKR no reconoce {symbol}")
    (t,) = ib.reqTickers(und)
    return und, t


def fetch_chain(ib: IB, symbol: str = "SPY", max_days: int = 65, width: float = 0.15) -> pd.DataFrame:
    und, t = fetch_spot(ib, symbol)
    ref = spot(t)
    if not ref > 0:
        raise LookupError(f"sin precio de {symbol}: revisa los permisos de datos de mercado")
    params = [p for p in ib.reqSecDefOptParams(symbol, "", und.secType, und.conId)
              if p.exchange == "SMART" and p.tradingClass == symbol]
    if not params:
        raise LookupError(f"sin cadena SMART para {symbol}")
    p = params[0]
    today = pd.Timestamp.now(tz="America/New_York").strftime("%Y%m%d")
    expirations = monthly_expirations(p.expirations, today, max_days)
    if not expirations:
        raise LookupError(f"sin vencimientos mensuales de {symbol} a {max_days} días o menos")
    # se piden los contratos que existen de verdad: p.strikes es la unión de todos los vencimientos
    contracts = []
    for e in expirations:
        listed = ib.reqContractDetails(Option(symbol, e, exchange="SMART", multiplier=p.multiplier, currency="USD",
                                              tradingClass=p.tradingClass))
        near = set(select_strikes([float(d.contract.strike) for d in listed], ref, width))
        contracts += [d.contract for d in listed if float(d.contract.strike) in near]
    rows = []
    for i in range(0, len(contracts), BATCH):
        # el subyacente va en cada lote para que su precio sea del mismo momento que las opciones
        u, *tickers = ib.reqTickers(und, *contracts[i:i + BATCH])
        ts = datetime.now(UTC)
        rows += [quote_row(x, u, ts) for x in tickers]
    if not rows:
        raise LookupError(f"ningún contrato válido para {symbol}")
    return pd.DataFrame(rows).sort_values(["expiration", "strike", "right"], ignore_index=True)


def save_chain(df: pd.DataFrame, data_dir: Path = DATA_DIR) -> Path:
    if df["symbol"].nunique() != 1:
        raise ValueError("una captura debe tener un solo símbolo")
    stamp = df["ts_utc"].max().strftime("%Y%m%dT%H%M%SZ")
    path = data_dir / "raw" / "options" / "ibkr" / df["symbol"].iloc[0] / f"{stamp}.parquet"
    if path.exists():
        raise FileExistsError(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(path, index=False)
    return path


def coverage(df: pd.DataFrame) -> dict:
    """Calidad de la captura: con cuántas filas se puede trabajar de verdad."""
    two_sided = (df["bid"] > 0) & (df["ask"] > 0)
    return {"filas": len(df), "con_bid_ask": int(two_sided.sum()),
            "cruzadas": int((two_sided & (df["bid"] > df["ask"])).sum()),
            "con_iv": int(df["ib_iv"].notna().sum()),
            "tipos_dato": sorted(df["market_data_type"].dropna().unique().tolist())}


def in_window(now: pd.Timestamp, start: str = "11:00", end: str = "11:30") -> bool:
    """¿Es día de mercado y estamos entre start y end, hora de Nueva York?"""
    ny = now.tz_convert("America/New_York")
    return bool(ny.normalize().tz_localize(None) in sessions() and start <= ny.strftime("%H:%M") <= end)


def captured_today(symbol: str, now: pd.Timestamp, data_dir: Path = DATA_DIR) -> bool:
    folder = data_dir / "raw" / "options" / "ibkr" / symbol
    return any(in_window(pd.to_datetime(f.stem, format="%Y%m%dT%H%M%SZ", utc=True), "11:00", "11:59")
               for f in folder.glob(f"{now.tz_convert('UTC'):%Y%m%d}T*.parquet"))
