"""Barras diarias de IBKR en el mismo formato largo que qr.data.sources.

Cada ticker se guarda en data/raw/ibkr/daily/<TICKER>.parquet y no se vuelve a pedir hasta
que se borra o se pasa refresh=True.

- `close`, open, high, low: whatToShow=TRADES (ajustado por splits, no por dividendos, como Yahoo).
- `adj_close`: cierre de ADJUSTED_LAST (splits y dividendos: retorno total).
- Solo RTH.
- Con SMART, IBKR corta la historia en el cambio de bolsa de cotización (TLT: 2016, IEF: 2017).
  LEGACY_EXCHANGE pide ese tramo a la bolsa anterior; ambas series están ajustadas a hoy.
"""
from __future__ import annotations

import time
from collections import deque
from collections.abc import Callable
from pathlib import Path

import pandas as pd
from ib_async import IB, Stock

from qr.data.sources import FIELDS
from qr.data.store import DATA_DIR

DURATION = "35 Y"
LEGACY_EXCHANGE = {"TLT": "ARCA", "IEF": "ARCA"}


class Pacer:
    """Por debajo del límite documentado: 60 peticiones en 10 minutos."""

    def __init__(self, n: int = 50, window: float = 600.0, gap: float = 1.0,
                 clock: Callable[[], float] = time.monotonic, sleep: Callable[[float], object] = time.sleep):
        self.n, self.window, self.gap, self.clock, self.sleep = n, window, gap, clock, sleep
        self.sent: deque[float] = deque()

    def wait(self) -> None:
        now = self.clock()
        pause = 0.0
        if len(self.sent) >= self.n:
            pause = self.sent[-self.n] + self.window - now
        if self.sent:
            pause = max(pause, self.sent[-1] + self.gap - now)
        if pause > 0:
            self.sleep(pause)
        self.sent.append(self.clock())
        while len(self.sent) > self.n:
            self.sent.popleft()


def to_long(ticker: str, trades: list, adjusted: list) -> pd.DataFrame:
    """Une las dos series. Exige que cubran las mismas fechas: si no, los datos están incompletos."""
    if not trades or not adjusted:
        raise LookupError(f"IBKR no devolvió barras para {ticker}")
    t = pd.DataFrame([{"date": b.date, **{f: float(getattr(b, f)) for f in ("open", "high", "low", "close", "volume")}}
                      for b in trades])
    a = pd.DataFrame([{"date": b.date, "adj_close": float(b.close)} for b in adjusted])
    out = t.merge(a, on="date", how="outer", validate="one_to_one")
    if out.isna().any().any():
        raise ValueError(f"{ticker}: TRADES y ADJUSTED_LAST no cubren las mismas fechas")
    out["date"] = pd.to_datetime(out["date"])
    out["ticker"] = ticker
    return out[["date", "ticker", *FIELDS]].sort_values("date", ignore_index=True)


def prepend(old: pd.DataFrame, new: pd.DataFrame, tol: float = 0.005) -> pd.DataFrame:
    """Antepone a `new` las fechas previas de `old`, tras comprobar que coinciden donde se solapan."""
    both = old.merge(new, on="date", suffixes=("_o", "_n"))
    if len(both) < 250:
        raise ValueError("solape insuficiente para empalmar")
    for f in ("close", "adj_close"):
        gap = (both[f"{f}_o"] / both[f"{f}_n"] - 1).abs().head(250).median()
        if gap > tol:
            raise ValueError(f"las series no casan en {f}: diferencia mediana {gap:.2%}")
    return pd.concat([old[old["date"] < new["date"].min()], new], ignore_index=True)


def drop_unfinished(df: pd.DataFrame, now: pd.Timestamp) -> pd.DataFrame:
    """Quita la barra de hoy si la sesión aún no ha cerrado (hora de Nueva York, margen hasta las 17)."""
    ny = now.tz_convert("America/New_York")
    last_ok = ny.normalize().tz_localize(None)
    if ny.hour < 17:
        last_ok -= pd.Timedelta(days=1)
    return df[df["date"] <= last_ok].reset_index(drop=True)


def _daily(ib: IB, pacer: Pacer, ticker: str, contract: Stock) -> pd.DataFrame:
    bars = []
    for what in ("TRADES", "ADJUSTED_LAST"):
        pacer.wait()
        bars.append(ib.reqHistoricalData(contract, "", DURATION, "1 day", what, True, 1, timeout=120))
    return to_long(ticker, *bars)


def fetch_ibkr(ib: IB, tickers: list[str], data_dir: Path = DATA_DIR, refresh: bool = False,
               pacer: Pacer | None = None, verbose: bool = True) -> pd.DataFrame:
    pacer = pacer or Pacer(sleep=ib.sleep)
    folder = data_dir / "raw" / "ibkr" / "daily"
    folder.mkdir(parents=True, exist_ok=True)
    parts = []
    for tk in tickers:
        path = folder / f"{tk}.parquet"
        if refresh or not path.exists():
            (c,) = ib.qualifyContracts(Stock(tk, "SMART", "USD"))
            if c is None:
                raise LookupError(f"IBKR no reconoce {tk}")
            df = _daily(ib, pacer, tk, c)
            if tk in LEGACY_EXCHANGE:
                df = prepend(_daily(ib, pacer, tk, Stock(tk, LEGACY_EXCHANGE[tk], "USD")), df)
            df = drop_unfinished(df, pd.Timestamp.now(tz="UTC"))
            df.to_parquet(path, index=False)
            if verbose:
                print(f"      {tk}: {len(df)} barras, {df['date'].min().date()} -> {df['date'].max().date()}")
        parts.append(pd.read_parquet(path))
    return pd.concat(parts, ignore_index=True)
