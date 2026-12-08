"""Descarga de datos. Único módulo que toca la red."""
from __future__ import annotations

import pandas as pd

FIELDS = ["open", "high", "low", "close", "adj_close", "volume"]


def fetch_yahoo(tickers: list[str], start: str = "1990-01-01", end: str | None = None) -> pd.DataFrame:
    """Descarga OHLCV diario de Yahoo. Devuelve formato largo: date, ticker, open..volume.

    `close` es sin ajustar (para costes/spread), `adj_close` incluye splits y dividendos
    (total return, el que se usa para retornos).
    """
    import yfinance as yf  # import perezoso: los tests no necesitan red

    raw = yf.download(
        tickers, start=start, end=end, auto_adjust=False, actions=False,
        group_by="column", progress=False, threads=True,
    )
    if raw.empty:
        raise RuntimeError("Yahoo no devolvió datos (¿sin red o ticker inválido?)")
    raw = raw.rename(columns={"Open": "open", "High": "high", "Low": "low", "Close": "close",
                              "Adj Close": "adj_close", "Volume": "volume"}, level=0)
    long = raw.stack(level=1, future_stack=True).reset_index()
    long.columns = ["date", "ticker", *long.columns[2:]]
    long = long.dropna(subset=["adj_close"])
    long["date"] = pd.to_datetime(long["date"]).dt.tz_localize(None).dt.normalize()
    return long[["date", "ticker", *FIELDS]].sort_values(["ticker", "date"]).reset_index(drop=True)


def fetch_riskfree(start: str = "1990-01-01", end: str | None = None) -> pd.Series:
    """Rendimiento anual del T-bill a 13 semanas (^IRX de Yahoo), en decimal (0.05 = 5%).

    Es una tasa de descuento anualizada; como aproximación de rf diario sobra.
    """
    import yfinance as yf

    raw = yf.download("^IRX", start=start, end=end, auto_adjust=False, progress=False)
    if raw.empty:
        raise RuntimeError("Yahoo no devolvió ^IRX")
    s = raw["Close"]
    if isinstance(s, pd.DataFrame):
        s = s.iloc[:, 0]
    s = s.dropna() / 100.0
    s.index = pd.to_datetime(s.index).tz_localize(None).normalize()
    s.name = "rf_annual"
    return s
