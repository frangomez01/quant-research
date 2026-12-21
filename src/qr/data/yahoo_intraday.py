"""Velas de 1 minuto de Yahoo (máximo 30 días hacia atrás, 7 por petición). Solo para desarrollo."""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from qr.data.store import DATA_DIR

YAHOO_1M = DATA_DIR / "raw" / "yahoo" / "1m"


def fetch_1m(ticker: str, now: pd.Timestamp | None = None, days: int = 29, block: int = 7) -> pd.DataFrame:
    """Índice `time` en UTC (inicio de vela). Descarta la vela en curso."""
    import yfinance as yf

    now = now or pd.Timestamp.now(tz="UTC")
    start, parts = now - pd.Timedelta(days=days), []
    while start < now:
        end = min(start + pd.Timedelta(days=block), now)
        raw = yf.Ticker(ticker).history(start=start.to_pydatetime(), end=end.to_pydatetime(), interval="1m",
                                        prepost=True, auto_adjust=False)
        if len(raw):
            raw.index = raw.index.tz_convert("UTC")
            parts.append(raw.rename(columns=str.lower)[["open", "high", "low", "close", "volume"]])
        start = end
    if not parts:
        raise RuntimeError(f"Yahoo no devolvió velas de 1 min para {ticker}")
    df = pd.concat(parts)
    df = df[~df.index.duplicated(keep="last")].sort_index().dropna()
    df.index.name = "time"
    return df[(df.index.second == 0) & (df.index <= now - pd.Timedelta(minutes=2))]


def update_1m(ticker: str, folder: Path = YAHOO_1M) -> pd.DataFrame:
    """Une lo descargado con lo ya guardado: relanzarlo alarga la historia más allá de 30 días."""
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{ticker.replace('=', '_')}.parquet"
    new = fetch_1m(ticker)
    if path.exists():
        old = pd.read_parquet(path)
        new = pd.concat([old[~old.index.isin(new.index)], new]).sort_index()
    new.to_parquet(path)
    return new
