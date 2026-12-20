"""Estrategias de las fichas 009-012 (hipótesis y fuentes en ideas/)."""
from __future__ import annotations

import numpy as np
import pandas as pd

from qr.data.calendar import month_position

from .baselines import _first_of_period
from .indicators import wilder


def turn_of_month(first_day: int = 3):
    """Invertido en los retornos de la última sesión del mes y de las `first_day` primeras del siguiente.

    El motor ejecuta en t+1: la orden de entrada se da cuando quedan 2 sesiones (se compra al
    cierre de la penúltima) y la de salida en la sesión first_day - 1 (se vende al cierre de first_day).
    """
    def f(prices: pd.DataFrame) -> pd.DataFrame:
        pos = month_position(prices.index)
        on = (pos["left"] <= 2) | (pos["day"] < first_day - 1)
        w = on.astype(float).to_numpy()
        change = np.r_[True, w[1:] != w[:-1]]
        out = pd.DataFrame(np.nan, index=prices.index, columns=prices.columns)
        out.loc[change] = np.repeat(w[change][:, None] / prices.shape[1], prices.shape[1], axis=1)
        return out
    return f


def dual_momentum(rf_annual: pd.Series, risky: tuple[str, ...] = ("SPY", "EFA"), safe: str = "IEF",
                  lookback: int = 252):
    """Mensual: el activo de riesgo con más retorno a 12 meses si bate a las letras; si no, `safe`."""
    def f(prices: pd.DataFrame) -> pd.DataFrame:
        mom = prices[list(risky)] / prices[list(risky)].shift(lookback) - 1
        rf = rf_annual.reindex(prices.index.union(rf_annual.index)).ffill().reindex(prices.index)
        bill = rf.rolling(lookback).mean() * (lookback / 252)
        ready = mom.notna().all(axis=1) & bill.notna() & prices[safe].notna()
        out = pd.DataFrame(np.nan, index=prices.index, columns=prices.columns)
        for d in prices.index[_first_of_period(prices.index, "M") & ready.to_numpy()]:
            best = mom.loc[d].idxmax()
            out.loc[d] = 0.0
            out.loc[d, best if mom.loc[d, best] > bill[d] else safe] = 1.0
        return out
    return f


def xs_momentum(lookback: int = 252, skip: int = 21, top: int = 3):
    """Mensual: equiponderado en los `top` activos con más retorno entre t-lookback y t-skip."""
    def f(prices: pd.DataFrame) -> pd.DataFrame:
        mom = prices.shift(skip) / prices.shift(lookback) - 1
        mask = _first_of_period(prices.index, "M") & mom.notna().all(axis=1).to_numpy()
        rank = mom.rank(axis=1, ascending=False, method="first")
        out = pd.DataFrame(np.nan, index=prices.index, columns=prices.columns)
        out.loc[mask] = ((rank <= top).astype(float) / top).loc[mask]
        return out
    return f


def rsi(prices: pd.DataFrame, n: int = 14) -> pd.DataFrame:
    d = prices.diff()
    up, down = wilder(d.clip(lower=0), n), wilder(-d.clip(upper=0), n)
    return 100 * up / (up + down)


def rsi_bollinger(n: int = 20, k: float = 2.0, rsi_n: int = 14, rsi_max: float = 30.0):
    """Por activo (1/N cada uno): compra si cierre < banda inferior y RSI < rsi_max; sale al superar la media."""
    def f(prices: pd.DataFrame) -> pd.DataFrame:
        mid = prices.rolling(n).mean()
        low = mid - k * prices.rolling(n).std(ddof=0)
        state = pd.DataFrame(np.nan, index=prices.index, columns=prices.columns)
        state[prices > mid] = 0.0
        state[(prices < low) & (rsi(prices, rsi_n) < rsi_max)] = 1.0
        state = state.ffill().fillna(0.0)
        changed = state.ne(state.shift()).any(axis=1)
        return (state / prices.shape[1]).where(changed)
    return f
