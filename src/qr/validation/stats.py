"""Inferencia sobre el Sharpe: error estándar, PSR y Deflated Sharpe Ratio.

Referencias:
- Lo (2002), Mertens (2002): varianza del Sharpe con no normalidad.
- Bailey & López de Prado (2012) "The Sharpe Ratio Efficient Frontier" (PSR).
- Bailey & López de Prado (2014) "The Deflated Sharpe Ratio" (DSR).

Todo se calcula con Sharpe POR PERIODO (no anualizado); `annualize` solo para mostrar.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats as st

EULER_GAMMA = 0.5772156649015329


def _moments(returns: pd.Series | np.ndarray):
    r = np.asarray(pd.Series(returns).dropna(), dtype=float)
    T = len(r)
    sd = r.std(ddof=1)
    sr = r.mean() / sd if sd > 0 else 0.0
    skew = float(st.skew(r, bias=False)) if T > 2 else 0.0
    kurt = float(st.kurtosis(r, fisher=False, bias=False)) if T > 3 else 3.0  # no excess
    return sr, T, skew, kurt


def sharpe_se(sr: float, T: int, skew: float = 0.0, kurt: float = 3.0) -> float:
    """Error estándar del Sharpe por periodo (Mertens)."""
    var = (1 - skew * sr + (kurt - 1) / 4 * sr ** 2) / (T - 1)
    return float(np.sqrt(max(var, 1e-18)))


def psr(returns, sr_benchmark: float = 0.0) -> float:
    """P(Sharpe verdadero > sr_benchmark). sr_benchmark por periodo."""
    sr, T, skew, kurt = _moments(returns)
    return float(st.norm.cdf((sr - sr_benchmark) / sharpe_se(sr, T, skew, kurt)))


def expected_max_sharpe(n_trials: int, var_trials: float) -> float:
    """E[max Sharpe] de n_trials estrategias SIN edge cuya dispersión de Sharpe es var_trials."""
    if n_trials <= 1:
        return 0.0
    z1 = st.norm.ppf(1 - 1.0 / n_trials)
    z2 = st.norm.ppf(1 - 1.0 / (n_trials * np.e))
    return float(np.sqrt(var_trials) * ((1 - EULER_GAMMA) * z1 + EULER_GAMMA * z2))


def dsr(returns, n_trials: int, var_trials: float | None = None) -> float:
    """Deflated Sharpe: PSR contra el máximo Sharpe esperado por azar tras n_trials pruebas.

    var_trials: varianza de los Sharpe (por periodo) de las pruebas realizadas. Si no se
    conoce, se usa la varianza teórica de un Sharpe nulo, 1/(T-1), que es una cota optimista
    (pruebas muy correlacionadas tienen menos dispersión, pero también menos N efectivo).
    """
    _, T, _, _ = _moments(returns)
    if var_trials is None:
        var_trials = 1.0 / (T - 1)
    return psr(returns, expected_max_sharpe(n_trials, var_trials))


def min_track_record(returns, sr_benchmark: float = 0.0, prob: float = 0.95) -> float:
    """Periodos mínimos necesarios para que PSR >= prob (MinTRL)."""
    sr, _, skew, kurt = _moments(returns)
    if sr <= sr_benchmark:
        return float("inf")
    z = st.norm.ppf(prob)
    return float(1 + (1 - skew * sr + (kurt - 1) / 4 * sr ** 2) * (z / (sr - sr_benchmark)) ** 2)


def annualize(sr_period: float, periods: int = 252) -> float:
    return sr_period * np.sqrt(periods)
