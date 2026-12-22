"""Hipótesis nula por simulación: estrategias de timing aleatorio sobre el mismo activo.

Responde a: "¿qué Sharpe sale por pura suerte con una estrategia que entra y sale con
esta frecuencia?". Si tu estrategia no supera holgadamente esa distribución, no hay señal.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from qr.backtest.engine import BacktestResult


def random_timing_sharpes(excess: pd.Series, n: int = 1000, mean_hold: float = 20.0,
                          long_short: bool = False, periods: int = 252, seed: int | None = 0) -> np.ndarray:
    """Posiciones aleatorias que cambian con prob 1/mean_hold cada día. Sharpe anualizado."""
    x = np.asarray(excess.dropna(), dtype=float)
    rng = np.random.default_rng(seed)
    T = len(x)
    switch = rng.random((n, T)) < 1.0 / mean_hold
    state = rng.random(n) < 0.5
    pos = np.empty((n, T))
    for t in range(T):
        state = np.where(switch[:, t], ~state, state)
        pos[:, t] = state
    if long_short:
        pos = 2 * pos - 1
    r = pos * x
    sd = r.std(axis=1, ddof=1)
    return np.sqrt(periods) * r.mean(axis=1) / np.where(sd > 0, sd, np.nan)


def empirical_p_value(observed: float, null: np.ndarray) -> float:
    """P(null >= observed) con corrección +1 (nunca da 0)."""
    null = null[~np.isnan(null)]
    return float((1 + np.sum(null >= observed)) / (1 + len(null)))


def monthly_cvar(r: pd.Series, q: float = 0.05) -> float:
    """Pérdida media en el 5% de peores meses (positiva = pérdida)."""
    m = (1 + r).groupby(r.index.to_period("M")).prod() - 1
    k = max(1, int(np.ceil(q * len(m))))
    return float(-m.nsmallest(k).mean())


def shifted_null(res: BacktestResult, prices: pd.DataFrame, n: int = 2000, seed: int = 0) -> float:
    """p-valor frente a la misma secuencia de posiciones (y costes) desplazada en el tiempo al azar.

    Conserva exposición, duración y rotación; solo rompe la relación entre señal y retorno.
    """
    ix = res.returns.index
    ex = prices.pct_change().reindex(ix).sub(res.rf, axis=0).to_numpy()
    w = res.weights.shift(1).fillna(0.0).to_numpy()
    c = res.costs.to_numpy()

    def s(k: int) -> float:
        x = (np.roll(w, k, axis=0) * ex).sum(axis=1) - np.roll(c, k)
        return float(x.mean() / x.std(ddof=1))

    obs = s(0)
    if not np.isfinite(obs):
        raise ValueError("precios con NaN: el p-valor saldría mínimo por error")
    ks = np.random.default_rng(seed).integers(21, len(ix) - 21, n)
    return float((1 + sum(s(int(k)) >= obs for k in ks)) / (1 + n))
