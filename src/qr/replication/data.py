"""Datos diarios OHLC para replicación: descarga reproducible (Yahoo) y carga con holdout sellado.

data/raw/replication/daily.parquet   formato largo de qr.data.sources.fetch_yahoo, historia completa
data/raw/replication/rf.parquet      T-bill 13 semanas (^IRX), anual en decimal

`load_bars` corta en HOLDOUT_START salvo allow_holdout=True y devuelve, además del OHLC sin ajustar
(para señales como el IBS), aopen/ahigh/alow/aclose ajustados por dividendos y splits (para retornos).
"""
from __future__ import annotations

import json

import pandas as pd

from qr.data.store import DATA_DIR, frame_hash
from qr.data.universe import HOLDOUT_START

REPL_DIR = DATA_DIR / "raw" / "replication"
TICKERS = ["SPY", "QQQ", "DIA", "^GSPC", "^NDX", "^DJI", "^GDAXI", "^STOXX50E", "YM=F", "ES=F", "NQ=F"]


def download(tickers: list[str] = TICKERS, start: str = "1985-01-01") -> dict:
    from qr.data.sources import fetch_riskfree, fetch_yahoo
    REPL_DIR.mkdir(parents=True, exist_ok=True)
    px = fetch_yahoo(tickers, start=start)
    px.to_parquet(REPL_DIR / "daily.parquet", index=False)
    rf = fetch_riskfree(start=start)
    rf.to_frame().to_parquet(REPL_DIR / "rf.parquet")
    pre = px[px["date"] < HOLDOUT_START]
    manifest = {"tickers": {t: [str(g["date"].min().date()), str(g["date"].max().date()), int(len(g))]
                            for t, g in px.groupby("ticker")},
                "hash_pre_holdout": frame_hash(pre)}
    (REPL_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def bars_from_long(long: pd.DataFrame, ticker: str) -> pd.DataFrame:
    g = long[long["ticker"] == ticker].set_index("date").sort_index()
    g = g[~g.index.duplicated(keep="last")]
    g = g.dropna(subset=["open", "high", "low", "close"])
    g = g[(g[["open", "high", "low", "close"]] > 0).all(axis=1)]
    # algunos índices antiguos traen open = 0 o high < close por errores de Yahoo: se acota
    g["high"] = g[["high", "open", "close"]].max(axis=1)
    g["low"] = g[["low", "open", "close"]].min(axis=1)
    f = (g["adj_close"] / g["close"]).fillna(1.0)
    for c in ("open", "high", "low", "close"):
        g["a" + c] = g[c] * f
    return g[["open", "high", "low", "close", "aopen", "ahigh", "alow", "aclose", "volume"]]


def load_bars(ticker: str, allow_holdout: bool = False) -> pd.DataFrame:
    long = pd.read_parquet(REPL_DIR / "daily.parquet")
    b = bars_from_long(long, ticker)
    return b if allow_holdout else b[b.index < HOLDOUT_START]


def load_rf(allow_holdout: bool = False) -> pd.Series:
    s = pd.read_parquet(REPL_DIR / "rf.parquet").iloc[:, 0]
    return s if allow_holdout else s[s.index < HOLDOUT_START]


def splice(early: pd.DataFrame, late: pd.DataFrame) -> pd.DataFrame:
    """Usa `late` desde su primer día y `early` antes, escalado para que los ajustados empalmen."""
    t0 = late.index[0]
    e = early[early.index < t0].copy()
    if t0 in early.index:
        k = late["aclose"].iloc[0] / early.loc[t0, "aclose"]
        for c in ("aopen", "ahigh", "alow", "aclose"):
            e[c] = e[c] * k
    return pd.concat([e, late])


def rf_daily(rf_annual: pd.Series, index: pd.DatetimeIndex) -> pd.Series:
    from qr.backtest.engine import rf_per_period
    return rf_per_period(index, rf_annual)
