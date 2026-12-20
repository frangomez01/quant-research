"""Benchmarks buy & hold."""
from __future__ import annotations

import pandas as pd

from .metrics import summary


def buy_and_hold_returns(prices: pd.DataFrame) -> pd.DataFrame:
    """Retornos diarios de mantener cada activo (precios ajustados ⇒ total return)."""
    return prices.pct_change().iloc[1:]


def equal_weight_returns(prices: pd.DataFrame, rebalance: str = "M") -> pd.Series:
    """Cartera equiponderada rebalanceada al último día de cada periodo `rebalance` ("M", "Q"...).

    Entre rebalanceos los pesos derivan con los precios. Sin costes (los añade el motor, backtest/engine.py).
    """
    rets = prices.pct_change().iloc[1:]
    n = prices.shape[1]
    w = pd.Series(1.0 / n, index=prices.columns)
    idx = prices.index.to_series()
    period_ends = set(idx.groupby(prices.index.to_period(rebalance)).max())
    out = []
    for d, r in rets.iterrows():
        port = float((w * r).sum())
        out.append(port)
        w = w * (1 + r) / (1 + port)
        if d in period_ends:
            w[:] = 1.0 / n
    return pd.Series(out, index=rets.index, name="EW")


def buy_and_hold_table(prices: pd.DataFrame, periods: int = 252) -> pd.DataFrame:
    rets = buy_and_hold_returns(prices)
    rows = {c: summary(rets[c], periods) for c in rets.columns}
    if prices.shape[1] > 1:
        rows["EW_monthly"] = summary(equal_weight_returns(prices), periods)
    return pd.DataFrame(rows).T
