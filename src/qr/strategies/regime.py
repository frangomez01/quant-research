"""Selector de régimen (ADX + pendiente de la SMA50) y su variante con COT ([013])."""
from __future__ import annotations

import pandas as pd

from .indicators import adx
from .published import rsi_bollinger


def regime_selector(ohlc: dict[str, pd.DataFrame], adx_min: float = 20.0, slope_days: int = 20,
                    crowded: pd.DataFrame | None = None):
    """Por activo, 1/N cada uno:

    - ADX(14) > adx_min y SMA50 subiendo: tendencia alcista -> largo si SMA20 > SMA50.
    - ADX(14) > adx_min y SMA50 sin subir: caja.
    - ADX(14) <= adx_min: rango -> RSI + Bollinger.
    `crowded`: matriz booleana (fechas de disponibilidad x activos); True -> sin largo ese activo.
    """
    def f(prices: pd.DataFrame) -> pd.DataFrame:
        h, l, c = (ohlc[k].reindex(prices.index)[prices.columns] for k in ("high", "low", "close"))
        a = adx(h, l, c)
        sma50 = prices.rolling(50).mean()
        slope = sma50 - sma50.shift(slope_days)
        follow = (prices.rolling(20).mean() > sma50).astype(float)
        dip = (rsi_bollinger()(prices).ffill() * prices.shape[1])
        pos = dip.where(a <= adx_min, follow.where(slope > 0, 0.0))
        if crowded is not None:
            known = crowded.reindex(crowded.index.union(prices.index)).ffill().reindex(prices.index)
            pos = pos.where(~known[prices.columns].fillna(False).astype(bool), 0.0)
        pos = pos.where(a.notna() & slope.notna())
        ready = pos.notna().all(axis=1)
        changed = pos.ne(pos.shift()).any(axis=1)
        return (pos / prices.shape[1]).where(ready & changed)
    return f
