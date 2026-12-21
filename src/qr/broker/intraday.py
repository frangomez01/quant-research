"""Barras intradía históricas de IBKR, por tramos y reanudables (para [019c] y [030]).

Cada tramo se guarda en data/raw/ibkr/intraday/<nombre>/<fin>.parquet; si el proceso se corta, al
relanzarlo se salta lo ya descargado. Se pide hacia atrás desde `end` hasta `start` o hasta que IBKR
devuelva tramos vacíos seguidos (fin de su historia). Fechas en UTC (formatDate=2).
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from qr.data.store import DATA_DIR

from .history import Pacer

INTRADAY_DIR = DATA_DIR / "raw" / "ibkr" / "intraday"
NO_PERMISSION = ("not subscribed", "no market data permissions", "market data permission")


class DataPermissionError(RuntimeError):
    """IBKR no da datos por falta de suscripción: no se guarda nada y se para."""


def bars_to_frame(bars: list) -> pd.DataFrame:
    if not bars:
        return pd.DataFrame(columns=["time", "open", "high", "low", "close"])
    df = pd.DataFrame([{"time": b.date, "open": float(b.open), "high": float(b.high),
                        "low": float(b.low), "close": float(b.close)} for b in bars])
    df["time"] = pd.to_datetime(df["time"], utc=True)
    return df


def fetch_chunks(ib, contract, name: str, what: str, bar_size: str, start: pd.Timestamp,
                 end: pd.Timestamp, step: pd.DateOffset = pd.DateOffset(months=1), duration: str = "1 M",
                 use_rth: bool = False, pacer: Pacer | None = None, out_dir: Path = INTRADAY_DIR,
                 max_empty: int = 3, log=print) -> Path:
    folder = out_dir / name
    folder.mkdir(parents=True, exist_ok=True)
    pacer = pacer or Pacer(sleep=ib.sleep)
    t, empty = pd.Timestamp(end).tz_convert("UTC") if pd.Timestamp(end).tzinfo else pd.Timestamp(end, tz="UTC"), 0
    start = pd.Timestamp(start, tz="UTC") if pd.Timestamp(start).tzinfo is None else pd.Timestamp(start)
    errors: list[str] = []

    def on_error(req_id, code, msg, *args):
        errors.append(f"{code} {msg}")

    if hasattr(ib, "errorEvent"):
        ib.errorEvent += on_error
    while t > start:
        path = folder / f"{t:%Y%m%d}.parquet"
        if path.exists():
            empty = 0 if len(pd.read_parquet(path)) else empty + 1
        else:
            pacer.wait()
            errors.clear()
            bars = ib.reqHistoricalData(contract, endDateTime=t.strftime("%Y%m%d-%H:%M:%S"), durationStr=duration,
                                        barSizeSetting=bar_size, whatToShow=what, useRTH=use_rth, formatDate=2,
                                        timeout=180)
            df = bars_to_frame(bars or [])
            if df.empty and any(k in e.lower() for e in errors for k in NO_PERMISSION):
                raise DataPermissionError(f"{name}: {errors[-1]}")
            df.to_parquet(path, index=False)
            empty = 0 if len(df) else empty + 1
            log(f"{name} {t:%Y-%m-%d}: {len(df)} barras")
        if empty >= max_empty:
            log(f"{name}: {max_empty} tramos vacíos seguidos, fin de la historia en IBKR")
            break
        t = t - step
    return folder


def load_chunks(name: str, out_dir: Path = INTRADAY_DIR) -> pd.DataFrame:
    parts = [pd.read_parquet(p) for p in sorted((out_dir / name).glob("*.parquet"))]
    parts = [p for p in parts if len(p)]
    if not parts:
        raise FileNotFoundError(f"sin datos en {out_dir / name}")
    df = pd.concat(parts).drop_duplicates("time").sort_values("time").set_index("time")
    return df
