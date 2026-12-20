"""[016a] Internal Bar Strength (reel de italian_founder; Pagonidis 2013).

Regla publicada: a las 15:55 de Nueva York, IBS = (precio - mínimo del día) / (máximo - mínimo).
IBS < 0,20 → comprar. Vender en un control posterior de las 15:55 en el que IBS > 0,5. Sin stop.

Con datos diarios, las 15:55 se aproximan con el cierre (RESEARCH_LOG [016]): la señal usa el OHLC
sin ajustar y la operación se hace al cierre ajustado (aclose) del mismo día. `execution="next_open"`
es el diagnóstico sin look-ahead: misma señal, ejecución en la apertura siguiente.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from qr.replication.trades import TRADE_COLUMNS, empty_trades


def ibs(bars: pd.DataFrame) -> pd.Series:
    rng = bars["high"] - bars["low"]
    return ((bars["close"] - bars["low"]) / rng).where(rng > 0)


def ibs_trades(bars: pd.DataFrame, entry: float = 0.20, exit: float = 0.50,
               execution: str = "close") -> pd.DataFrame:
    if execution not in ("close", "next_open"):
        raise ValueError(execution)
    x = ibs(bars).to_numpy()
    idx = bars.index
    px = bars["aclose"].to_numpy() if execution == "close" else bars["aopen"].shift(-1).to_numpy()
    shift = 0 if execution == "close" else 1
    rows = []
    in_pos, e_i = False, -1
    for i in range(len(idx) - shift):
        if np.isnan(x[i]) or np.isnan(px[i]):
            continue
        if not in_pos and x[i] < entry:
            in_pos, e_i = True, i
        elif in_pos and i > e_i and x[i] > exit:
            rows.append((idx[e_i + shift], px[e_i], idx[i + shift], px[i], 1, execution == "close"))
            in_pos = False
    if in_pos and e_i + shift < len(idx) - 1:      # cierra lo abierto al final de los datos
        rows.append((idx[e_i + shift], px[e_i], idx[-1], float(bars["aclose"].iloc[-1]), 1, execution == "close"))
    if not rows:
        return empty_trades()
    out = pd.DataFrame(rows, columns=TRADE_COLUMNS)
    out["side"] = out["side"].astype(int)
    return out
