"""Hipótesis nula por simulación: estrategias de timing aleatorio sobre el mismo activo.

Responde a: "¿qué Sharpe sale por pura suerte con una estrategia que entra y sale con
esta frecuencia?". Si tu estrategia no supera holgadamente esa distribución, no hay señal.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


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


def random_entry_targets(eligible: np.ndarray, durations: np.ndarray, n: int, weight: float,
                         rng: np.random.Generator) -> np.ndarray:
    """Pesos objetivo (n, T) de entradas al azar en un activo: mismas operaciones y duraciones que la estrategia.

    `eligible[t]`: se puede dar señal de entrada en el cierre de t. Una operación de duración d con señal en s
    entra en la apertura de s+1, sale en la de s+1+d y no admite otra señal hasta el cierre de ese día.
    """
    T = len(eligible)
    days = np.flatnonzero(eligible)
    out = np.full((n, T), np.nan)
    for i in range(n):
        busy = np.zeros(T + 1, dtype=bool)  # s..s+d ocupados; s+1+d ya puede dar señal
        for d in rng.permutation(durations):
            for _ in range(10_000):
                s = int(days[rng.integers(len(days))])
                if s + 1 + d < T and not busy[s:s + d + 1].any():
                    break
            else:
                raise RuntimeError("no caben las operaciones sin solaparse")
            busy[s:s + d + 1] = True
            out[i, s], out[i, s + d] = weight, 0.0
    return out
