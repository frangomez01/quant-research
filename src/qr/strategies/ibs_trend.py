"""[037a] IBS con filtro de tendencia, solo largos. Señal al cierre de t; se ejecuta en la apertura de t+1.

- Entrada: fuera de mercado, IBS < entry y cierre > SMA(sma).
- Salida: IBS > exit, o `max_hold` sesiones en posición (la de entrada cuenta como la 1).
- La salida manda: el día en que se decide salir no se decide entrar.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .ibs import ibs

# Los precios de Yahoo llevan ruido de coma flotante (~1e-5 en el IBS) y ajustar por dividendos añade más. Sin
# redondear, un IBS que vale exactamente 0,20 o 0,80 cae a un lado u otro del umbral al azar.
IBS_DECIMALS = 4
SPAN_COLUMNS = ["asset", "signal", "entry", "exit_signal", "exit", "reason"]


def above_sma(close: pd.Series, sma: int = 200) -> pd.Series:
    c = close.dropna()
    return (c > c.rolling(sma, min_periods=sma).mean()).reindex(close.index, fill_value=False)


def ibs_trend_spans(bars: dict[str, pd.DataFrame], entry: float = 0.20, exit: float = 0.80,
                    max_hold: int = 5, sma: int = 200) -> pd.DataFrame:
    """Operaciones como posiciones de fila. `bars`: activo -> OHLC con el mismo índice.

    exit_signal y exit valen -1 si la operación sigue abierta con los datos disponibles.
    """
    rows = []
    for a, b in bars.items():
        x, up = ibs(b).round(IBS_DECIMALS).to_numpy(), above_sma(b["close"], sma).to_numpy()
        n, t = len(b), 0
        while t < n:
            if not (up[t] and x[t] < entry):
                t += 1
                continue
            sig, e, t = t, t + 1, t + 1
            reason = "abierta"
            while t < n:
                if x[t] > exit:
                    reason = "ibs"
                elif t - e + 1 >= max_hold:
                    reason = "sesiones"
                if reason != "abierta":
                    break
                t += 1
            done = reason != "abierta"
            rows.append((a, sig, e, t if done else -1, t + 1 if done else -1, reason))
            t += 1
    return pd.DataFrame(rows, columns=SPAN_COLUMNS)


def spans_to_targets(spans: pd.DataFrame, index: pd.DatetimeIndex, columns: list[str],
                     weight: float = 0.5) -> pd.DataFrame:
    """weight en el cierre de la señal, 0 en el de la señal de salida, NaN (no tocar) el resto."""
    out = np.full((len(index), len(columns)), np.nan)
    for s in spans.itertuples(index=False):
        j = columns.index(s.asset)
        out[s.signal, j] = weight
        if s.exit_signal >= 0:
            out[s.exit_signal, j] = 0.0
    return pd.DataFrame(out, index=index, columns=columns)
