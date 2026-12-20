"""[005] Cartera defensiva (roadmap v1, fase 5): cartera defensiva (RESEARCH_LOG [005])."""
from __future__ import annotations

import numpy as np
import pandas as pd


def defensive_portfolio(lookback_months: int = 12, cov_lookback: int = 60, target_vol: float = 0.10,
                        max_lev: float = 1.0, periods: int = 252):
    """1/N con filtro de tendencia por activo + escalado de la cartera a `target_vol`."""
    lb = 21 * lookback_months

    def f(prices: pd.DataFrame) -> pd.DataFrame:
        rets = prices.pct_change()
        mom = prices / prices.shift(lb) - 1
        per = prices.index.to_period("M")
        first = np.r_[True, per[1:] != per[:-1]]
        out = pd.DataFrame(np.nan, index=prices.index, columns=prices.columns)
        n = prices.shape[1]
        for i in np.flatnonzero(first):
            if i < max(lb, cov_lookback) or mom.iloc[i].isna().any():
                continue
            w = (mom.iloc[i] > 0).astype(float).to_numpy() / n
            cov = rets.iloc[i - cov_lookback + 1: i + 1].cov().to_numpy() * periods
            vol = float(np.sqrt(w @ cov @ w))
            scale = min(max_lev, target_vol / vol) if vol > 0 else 0.0
            out.iloc[i] = w * scale
        return out
    return f
