"""Precio diario de BTC de Coin Metrics (CC BY-NC 4.0: no se versiona, se descarga con el script)."""
from __future__ import annotations

import io
import urllib.request
from pathlib import Path

import pandas as pd

from .store import DATA_DIR
from .universe import HOLDOUT_START

URL = "https://raw.githubusercontent.com/coinmetrics/data/master/csv/btc.csv"
PATH = DATA_DIR / "raw" / "coinmetrics" / "btc_priceusd.csv"


def parse_btc(csv_text: str, end: pd.Timestamp = HOLDOUT_START) -> pd.Series:
    """PriceUSD con fecha < end: el holdout se descarta antes de guardar nada."""
    df = pd.read_csv(io.StringIO(csv_text), usecols=["time", "PriceUSD"], parse_dates=["time"])
    s = df[df["time"] < end].dropna().set_index("time")["PriceUSD"]
    s.index.name = "date"
    if not s.index.is_unique or not s.index.is_monotonic_increasing or (s <= 0).any():
        raise ValueError("serie de Coin Metrics con fechas repetidas, desordenadas o precios <= 0")
    if s.index.to_series().diff().dt.days.max() > 1:
        raise ValueError("serie de Coin Metrics con huecos")
    return s.rename("BTC-USD")


def download_btc(path: Path = PATH) -> pd.Series:
    with urllib.request.urlopen(URL, timeout=60) as r:
        s = parse_btc(r.read().decode())
    path.parent.mkdir(parents=True, exist_ok=True)
    s.to_csv(path)
    return s


def load_btc(path: Path = PATH) -> pd.DataFrame:
    s = pd.read_csv(path, index_col="date", parse_dates=["date"])
    if s.index.max() >= HOLDOUT_START:
        raise ValueError("el fichero contiene fechas del holdout")
    return s
