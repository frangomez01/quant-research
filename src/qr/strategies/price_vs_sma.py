"""Filtros "precio > SMA(n)": largo o caja, 1/N por activo ([034])."""
from __future__ import annotations

import pandas as pd


def sma_ensemble(windows: tuple[int, ...] = (10, 20, 50, 100, 200)):
    """Exposición = fracción de medias con el precio por encima. Solo opera cuando cambia la señal."""
    def f(prices: pd.DataFrame) -> pd.DataFrame:
        votes = sum((prices > prices.rolling(n).mean()).astype(float) for n in windows) / len(windows)
        votes = votes / prices.shape[1]
        ready = prices.rolling(max(windows)).mean().notna().all(axis=1)
        changed = votes.where(ready, axis=0).ne(votes.where(ready, axis=0).shift()).any(axis=1)
        return votes.where(ready & changed, axis=0)
    return f


def price_above_sma(n: int):
    return sma_ensemble((n,))
