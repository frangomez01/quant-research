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


def select_expirations(expirations: list[str], asof: str, n: int, min_days: int = 1) -> list[str]:
    """Los n primeros vencimientos (AAAAMMDD) a min_days o más de asof."""
    limit = (pd.Timestamp(asof) + pd.Timedelta(days=min_days)).strftime("%Y%m%d")
    return sorted(e for e in expirations if e >= limit)[:n]


def select_strikes(strikes: list[float], ref: float, width: float) -> list[float]:
    """Strikes a ±width (fracción) del precio de referencia."""
    return sorted(k for k in strikes if abs(k - ref) <= width * ref + 1e-9)


def quote_row(t: Ticker, ref: float, ts: datetime) -> dict:
    c, g = t.contract, t.modelGreeks
    greek = (lambda f: getattr(g, f) if g and getattr(g, f) is not None else math.nan)
    return {
        "ts_utc": ts, "quote_time": t.time, "symbol": c.symbol, "con_id": c.conId,
        "expiration": pd.Timestamp(c.lastTradeDateOrContractMonth[:8]), "strike": float(c.strike),
        "right": c.right, "multiplier": float(c.multiplier or 100), "bid": price(t.bid), "ask": price(t.ask),
        "bid_size": price(t.bidSize), "ask_size": price(t.askSize), "last": price(t.last),
        "close": price(t.close), "volume": price(t.volume), "underlying_ref": ref,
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


def fetch_chain(ib: IB, symbol: str = "SPY", n_exp: int = 2, width: float = 0.03) -> pd.DataFrame:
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
    wanted = [Option(symbol, e, k, r, "SMART", p.multiplier, "USD", tradingClass=p.tradingClass)
              for e in select_expirations(p.expirations, today, n_exp)
              for k in select_strikes(p.strikes, ref, width) for r in ("C", "P")]
    # los strikes son la unión de todos los vencimientos: los que no existen vuelven como None
    contracts = [c for c in ib.qualifyContracts(*wanted) if c is not None]
    rows = []
    for i in range(0, len(contracts), BATCH):
        tickers = ib.reqTickers(*contracts[i:i + BATCH])
        ts = datetime.now(UTC)
        rows += [quote_row(x, ref, ts) for x in tickers]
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
