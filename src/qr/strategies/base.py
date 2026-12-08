"""Interfaz de estrategia: función pura precios -> pesos objetivo.

- Entrada: precios ajustados (fechas x tickers) hasta t.
- Salida: DataFrame mismo índice/columnas. Fila = pesos deseados con info hasta el cierre de esa fecha.
  Fila toda NaN = no rebalancear. El motor decide la ejecución (t+1).
- Prohibido: shift negativo, usar datos de otras fuentes no pasadas como argumento, I/O.
"""
from __future__ import annotations

from typing import Callable, Protocol

import numpy as np
import pandas as pd


class Strategy(Protocol):
    def __call__(self, prices: pd.DataFrame) -> pd.DataFrame: ...


def buy_and_hold(weights: dict[str, float] | None = None) -> Strategy:
    """Compra el primer día y no vuelve a operar."""
    def f(prices: pd.DataFrame) -> pd.DataFrame:
        w = weights or {c: 1.0 / prices.shape[1] for c in prices.columns}
        out = pd.DataFrame(np.nan, index=prices.index, columns=prices.columns)
        out.iloc[0] = pd.Series(w).reindex(prices.columns).fillna(0.0)
        return out
    return f


def periodic_rebalance(weights: dict[str, float] | None = None, freq: str = "M") -> Strategy:
    """Pesos fijos; la señal de rebalanceo se da el primer día de cotización de cada periodo.

    (Usar "último día del mes" exige saber que mañana cambia el mes: el test de
    truncamiento lo marca como look-ahead, con razón si no se usa calendario oficial.)
    """
    def f(prices: pd.DataFrame) -> pd.DataFrame:
        w = pd.Series(weights) if weights else pd.Series(1.0 / prices.shape[1], index=prices.columns)
        w = w.reindex(prices.columns).fillna(0.0)
        out = pd.DataFrame(np.nan, index=prices.index, columns=prices.columns)
        per = prices.index.to_period(freq)
        first = np.r_[True, per[1:] != per[:-1]]
        out.loc[first] = w.values
        return out
    return f


def from_signal(fn: Callable[[pd.DataFrame], pd.DataFrame]) -> Strategy:
    return fn
