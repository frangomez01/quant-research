"""Bootstrap estacionario (Politis & Romano 1994): bloques de longitud geométrica.

Mantiene la autocorrelación y la agrupación de volatilidad que un bootstrap iid destruye.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def stationary_indices(T: int, n_boot: int, mean_block: float = 20.0, seed: int | None = 0) -> np.ndarray:
    """Matriz (n_boot, T) de índices remuestreados."""
    rng = np.random.default_rng(seed)
    p = 1.0 / mean_block
    idx = np.empty((n_boot, T), dtype=np.int64)
    idx[:, 0] = rng.integers(0, T, n_boot)
    new_block = rng.random((n_boot, T)) < p
    starts = rng.integers(0, T, (n_boot, T))
    for t in range(1, T):
        idx[:, t] = np.where(new_block[:, t], starts[:, t], (idx[:, t - 1] + 1) % T)
    return idx


def _sharpe_rows(x: np.ndarray, periods: int) -> np.ndarray:
    sd = x.std(axis=1, ddof=1)
    return np.sqrt(periods) * x.mean(axis=1) / np.where(sd > 0, sd, np.nan)


def bootstrap_sharpe(excess: pd.Series, n_boot: int = 2000, mean_block: float = 20.0,
                     periods: int = 252, alpha: float = 0.05, seed: int | None = 0) -> dict:
    """IC percentil del Sharpe anualizado de una serie de retornos en exceso."""
    x = np.asarray(excess.dropna(), dtype=float)
    sims = _sharpe_rows(x[stationary_indices(len(x), n_boot, mean_block, seed)], periods)
    point = float(_sharpe_rows(x[None, :], periods)[0])
    lo, hi = np.nanpercentile(sims, [100 * alpha / 2, 100 * (1 - alpha / 2)])
    return {"sharpe": point, "ci_low": float(lo), "ci_high": float(hi),
            "p_le_0": float(np.mean(sims <= 0)), "n_boot": n_boot, "mean_block": mean_block}


def bootstrap_sharpe_diff(excess_a: pd.Series, excess_b: pd.Series, n_boot: int = 2000,
                          mean_block: float = 20.0, periods: int = 252, alpha: float = 0.05,
                          seed: int | None = 0) -> dict:
    """Diferencia pareada Sharpe(a) - Sharpe(b) con los MISMOS índices remuestreados
    (respeta la correlación entre estrategia y benchmark)."""
    df = pd.concat([excess_a, excess_b], axis=1, join="inner").dropna()
    a, b = df.iloc[:, 0].to_numpy(), df.iloc[:, 1].to_numpy()
    ix = stationary_indices(len(df), n_boot, mean_block, seed)
    d = _sharpe_rows(a[ix], periods) - _sharpe_rows(b[ix], periods)
    point = float(_sharpe_rows(a[None, :], periods)[0] - _sharpe_rows(b[None, :], periods)[0])
    lo, hi = np.nanpercentile(d, [100 * alpha / 2, 100 * (1 - alpha / 2)])
    return {"diff": point, "ci_low": float(lo), "ci_high": float(hi),
            "p_le_0": float(np.mean(d <= 0)), "n_boot": n_boot}


def bootstrap_max_dd(returns: pd.Series, n_boot: int = 2000, mean_block: float = 20.0,
                     alpha: float = 0.05, seed: int | None = 0) -> dict:
    """Distribución del max drawdown: el histórico es UNA realización; esto da su rango."""
    x = np.asarray(returns.dropna(), dtype=float)
    paths = np.cumprod(1 + x[stationary_indices(len(x), n_boot, mean_block, seed)], axis=1)
    dd = (paths / np.maximum.accumulate(paths, axis=1) - 1).min(axis=1)
    lo, med, hi = np.percentile(dd, [100 * alpha / 2, 50, 100 * (1 - alpha / 2)])
    return {"max_dd_median": float(med), "max_dd_worst": float(lo), "max_dd_best": float(hi)}


def bootstrap_max_dd_diff(returns_a: pd.Series, returns_b: pd.Series, n_boot: int = 2000,
                          mean_block: float = 20.0, alpha: float = 0.05, seed: int | None = 0) -> dict:
    """MaxDD(a) - MaxDD(b) con los mismos índices. Positivo = a cae menos que b."""
    df = pd.concat([returns_a, returns_b], axis=1, join="inner").dropna()
    ix = stationary_indices(len(df), n_boot, mean_block, seed)

    def mdd(x):
        p = np.cumprod(1 + x[ix], axis=1)
        return (p / np.maximum.accumulate(p, axis=1) - 1).min(axis=1)

    d = mdd(df.iloc[:, 0].to_numpy()) - mdd(df.iloc[:, 1].to_numpy())
    lo, hi = np.percentile(d, [100 * alpha / 2, 100 * (1 - alpha / 2)])
    return {"diff_median": float(np.median(d)), "ci_low": float(lo), "ci_high": float(hi),
            "p_le_0": float(np.mean(d <= 0))}
