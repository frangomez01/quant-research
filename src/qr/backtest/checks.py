"""Detección de look-ahead en estrategias por truncamiento.

Si una estrategia solo usa información pasada, los pesos calculados con datos hasta T
deben ser idénticos a los calculados con la serie completa para todas las fechas <= T.

Por defecto, 60 cortes: una fuga que solo actúa el último día del mes se detecta con probabilidad ~0,95
(con 5 cortes, ~0,2; ver [039]).
"""
from __future__ import annotations

from typing import Callable

import numpy as np
import pandas as pd


class LookAheadError(AssertionError):
    pass


def assert_no_lookahead(strategy: Callable[[pd.DataFrame], pd.DataFrame], prices: pd.DataFrame,
                        n_cuts: int = 60, min_history: int = 300, seed: int = 0) -> None:
    full = strategy(prices)
    rng = np.random.default_rng(seed)
    lo, hi = min_history, len(prices) - 2
    if hi <= lo:
        raise ValueError("serie demasiado corta para el test")
    for cut in sorted(rng.integers(lo, hi, size=n_cuts)):
        part = strategy(prices.iloc[: cut + 1])
        a = full.iloc[: cut + 1].reindex(columns=part.columns)
        if not np.allclose(a.to_numpy(dtype=float), part.to_numpy(dtype=float), equal_nan=True, atol=1e-12):
            bad = (~np.isclose(a.to_numpy(dtype=float), part.to_numpy(dtype=float), equal_nan=True)).any(axis=1)
            first = a.index[bad.argmax()]
            raise LookAheadError(f"pesos cambian al añadir datos futuros (corte {prices.index[cut].date()}, "
                                 f"primera diferencia {first.date()})")
