"""Indicadores causales (cada valor en t usa solo datos <= t)."""
from __future__ import annotations

import numpy as np
import pandas as pd


def realized_vol(prices: pd.DataFrame, lookback: int, periods: int = 252) -> pd.DataFrame:
    return prices.pct_change().rolling(lookback, min_periods=lookback).std() * np.sqrt(periods)


def wilder(x: pd.DataFrame | pd.Series, n: int):
    return x.ewm(alpha=1.0 / n, adjust=False, min_periods=n).mean()


def adx(high: pd.DataFrame, low: pd.DataFrame, close: pd.DataFrame, n: int = 14) -> pd.DataFrame:
    """ADX de Wilder sobre OHLC ajustado."""
    prev_close = close.shift(1)
    tr = pd.concat([high - low, (high - prev_close).abs(), (low - prev_close).abs()]).groupby(level=0).max()
    tr = tr.reindex(close.index)
    up = high.diff()
    down = -low.diff()
    plus_dm = up.where((up > down) & (up > 0), 0.0)
    minus_dm = down.where((down > up) & (down > 0), 0.0)
    atr = wilder(tr, n)
    pdi = 100 * wilder(plus_dm, n) / atr
    mdi = 100 * wilder(minus_dm, n) / atr
    dx = 100 * (pdi - mdi).abs() / (pdi + mdi).replace(0, np.nan)
    return wilder(dx, n)
