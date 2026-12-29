"""Velas de BTCUSDT al contado del archivo público de Binance (data.binance.vision, servido desde su bucket S3).

Solo se descargan meses anteriores al holdout. Cada zip se comprueba con su CHECKSUM. No se versiona.
"""
from __future__ import annotations

import hashlib
import io
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

from .store import DATA_DIR
from .universe import HOLDOUT_START

BASE = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision/data/spot/monthly/klines"
PATH = DATA_DIR / "raw" / "binance" / "btcusdt_15m.parquet"


def parse_klines(csv_bytes: bytes) -> pd.DataFrame:
    df = pd.read_csv(io.BytesIO(csv_bytes), header=None, usecols=range(6))
    df.columns = ["t", "open", "high", "low", "close", "volume"]
    df.index = pd.to_datetime(df.pop("t"), unit="ms")
    df.index.name = "open_time"
    return df.astype(float)


def _month(symbol: str, interval: str, month: str) -> pd.DataFrame:
    url = f"{BASE}/{symbol}/{interval}/{symbol}-{interval}-{month}.zip"
    with urllib.request.urlopen(url, timeout=60) as r:
        blob = r.read()
    with urllib.request.urlopen(url + ".CHECKSUM", timeout=60) as r:
        expected = r.read().decode().split()[0]
    if hashlib.sha256(blob).hexdigest() != expected:
        raise ValueError(f"checksum incorrecto: {month}")
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        return parse_klines(z.read(z.namelist()[0]))


def check_bars(df: pd.DataFrame) -> None:
    if not df.index.is_unique or not df.index.is_monotonic_increasing:
        raise ValueError("velas repetidas o desordenadas")
    if df.index.max() >= HOLDOUT_START:
        raise ValueError("el fichero contiene fechas del holdout")
    bad = ((df[["open", "high", "low", "close"]] <= 0).any(axis=1)
           | (df["high"] < df[["open", "close"]].max(axis=1)) | (df["low"] > df[["open", "close"]].min(axis=1)))
    if bad.any():
        raise ValueError(f"{int(bad.sum())} velas incoherentes")


def download(symbol: str = "BTCUSDT", interval: str = "15m", start: str = "2017-08", path: Path = PATH) -> pd.DataFrame:
    months = pd.period_range(start, HOLDOUT_START - pd.Timedelta(days=1), freq="M").astype(str)
    with ThreadPoolExecutor(8) as ex:
        df = pd.concat(ex.map(lambda m: _month(symbol, interval, m), months))
    check_bars(df)
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(path)
    return df


def load(path: Path = PATH) -> pd.DataFrame:
    df = pd.read_parquet(path)
    check_bars(df)
    return df
