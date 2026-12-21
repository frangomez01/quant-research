"""Velas horarias bid/ask de Dukascopy (datafeed público), para [019c].

Un archivo por mes y lado: https://datafeed.dukascopy.com/datafeed/<PAR>/<AAAA>/<MM>/<LADO>_candles_hour_1.bi5
(MM empieza en 00). Contenido: LZMA con registros big-endian de 24 bytes (segundos desde el inicio del mes,
apertura, cierre, mínimo, máximo como enteros, volumen float). Precio = entero / 1000 en pares con JPY y
/ 100000 en el resto.

Se guarda en el mismo formato que qr.broker.intraday (data/raw/ibkr/intraday/DUKA_<PAR>_<LADO>_1h/AAAAMMDD.parquet,
con el nombre del archivo = inicio de mes)
para que los estudios lean igual las dos fuentes. Descarga lenta a propósito (una petición cada `gap` s) y,
ante un 429, espera y reintenta con pausas crecientes.
"""
from __future__ import annotations

import lzma
import struct
import time
import urllib.error
import urllib.request

import numpy as np
import pandas as pd

URL = "https://datafeed.dukascopy.com/datafeed/{pair}/{y}/{m:02d}/{side}_candles_hour_1.bi5"


def point(pair: str) -> float:
    return 1e3 if "JPY" in pair else 1e5


def decode(raw: bytes, month_start: pd.Timestamp, pair: str) -> pd.DataFrame:
    if not raw:
        return pd.DataFrame(columns=["time", "open", "high", "low", "close"])
    data = lzma.decompress(raw)
    n = len(data) // 24
    rec = np.array(struct.unpack(">" + "5if" * n, data[: n * 24]), dtype=float).reshape(n, 6)
    p = point(pair)
    df = pd.DataFrame({"time": pd.Timestamp(month_start, tz="UTC") + pd.to_timedelta(rec[:, 0], unit="s"),
                       "open": rec[:, 1] / p, "close": rec[:, 2] / p, "low": rec[:, 3] / p, "high": rec[:, 4] / p})
    bad = (df["low"] > df[["open", "close"]].min(axis=1) + 1e-9) | (df["high"] < df[["open", "close"]].max(axis=1) - 1e-9)
    if bad.mean() > 0.01:
        raise ValueError("el orden de campos no es apertura, cierre, mínimo, máximo")
    return df[["time", "open", "high", "low", "close"]]


def fetch_month(pair: str, side: str, y: int, m: int, retries: int = 8, wait: float = 60.0) -> bytes:
    url = URL.format(pair=pair, y=y, m=m - 1, side=side)
    for k in range(retries):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return b""
            if e.code == 429 and k < retries - 1:
                time.sleep(wait * 2 ** k)
                continue
            raise
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if k < retries - 1:
                time.sleep(wait * 2 ** k)
                continue
            raise
    return b""


def download(pair: str, side: str, start: str, end: str, out_dir, gap: float = 2.0, log=print) -> None:
    folder = out_dir / f"DUKA_{pair}_{side}_1h"
    folder.mkdir(parents=True, exist_ok=True)
    for ms in pd.date_range(start, end, freq="MS"):
        if ms >= pd.Timestamp("2024-01-01"):
            break
        path = folder / f"{ms:%Y%m%d}.parquet"
        if path.exists():
            continue
        raw = fetch_month(pair, side, ms.year, ms.month)
        df = decode(raw, ms, pair)
        df.to_parquet(path, index=False)
        log(f"{pair} {side} {ms:%Y-%m}: {len(df)} velas")
        time.sleep(gap)
