"""Estrategias del estudio [004] (ver RESEARCH_LOG [004] para hipótesis y parrillas)."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .indicators import adx, realized_vol


def _first_of_period(index: pd.DatetimeIndex, freq: str) -> np.ndarray:
    per = index.to_period(freq)
    return np.r_[True, per[1:] != per[:-1]]


def vol_target(lookback: int = 20, target: float = 0.15, max_lev: float = 1.0, freq: str = "W"):
    """Peso = min(max_lev, target / vol realizada). Señal el primer día de cada `freq`."""
    def f(prices: pd.DataFrame) -> pd.DataFrame:
        vol = realized_vol(prices, lookback)
        w = (target / vol).clip(upper=max_lev)
        out = pd.DataFrame(np.nan, index=prices.index, columns=prices.columns)
        mask = _first_of_period(prices.index, freq) & w.notna().all(axis=1).to_numpy()
        out.loc[mask] = w.loc[mask].to_numpy()
        return out
    return f


def tsmom(lookback_months: int = 12, weighting: str = "equal", vol_lookback: int = 60):
    """Long/flat por activo si retorno de `lookback_months` > 0. Señal el primer día de mes.

    weighting="equal": 1/N por activo con señal positiva (resto en caja).
    weighting="invvol": pesos ∝ 1/vol sobre TODO el universo (suma 1), solo se mantienen los positivos.
    """
    lb = 21 * lookback_months

    def f(prices: pd.DataFrame) -> pd.DataFrame:
        mom = prices / prices.shift(lb) - 1
        on = (mom > 0).astype(float)
        if weighting == "equal":
            base = pd.DataFrame(1.0 / prices.shape[1], index=prices.index, columns=prices.columns)
        elif weighting == "invvol":
            iv = 1.0 / realized_vol(prices, vol_lookback)
            base = iv.div(iv.sum(axis=1), axis=0)
        else:
            raise ValueError(weighting)
        w = on * base
        ready = mom.notna().all(axis=1) & base.notna().all(axis=1)
        out = pd.DataFrame(np.nan, index=prices.index, columns=prices.columns)
        mask = _first_of_period(prices.index, "M") & ready.to_numpy()
        out.loc[mask] = w.loc[mask].to_numpy()
        return out
    return f


def sma_cross(fast: int = 20, slow: int = 50, adx_ohlc: dict[str, pd.DataFrame] | None = None,
              adx_n: int = 14, adx_min: float = 20.0):
    """Long si SMA(fast) > SMA(slow) [y ADX > adx_min], si no caja. Señal diaria.

    `adx_ohlc`: {"high", "low", "close"} ajustados; se recortan al índice recibido, así la
    estrategia sigue siendo causal ante el test de truncamiento.
    """
    def f(prices: pd.DataFrame) -> pd.DataFrame:
        on = prices.rolling(fast).mean() > prices.rolling(slow).mean()
        ready = prices.rolling(slow).mean().notna()
        if adx_ohlc is not None:
            h, l, c = (adx_ohlc[k].reindex(prices.index)[prices.columns] for k in ("high", "low", "close"))
            a = adx(h, l, c, adx_n)
            on = on & (a > adx_min)
            ready = ready & a.notna()
        return on.astype(float).where(ready, 0.0)
    return f
