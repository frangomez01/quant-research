"""[016d] Momentum absoluto a 12 meses (reel de italian_founder; Moskowitz, Ooi y Pedersen 2012).

Regla publicada: el primer día de cada mes, estar invertido solo si el cierre del mes anterior está
por encima del cierre de 12 meses antes; si no, liquidez. Sin stop ni objetivo.

Implementación (RESEARCH_LOG [016]): la señal usa los cierres de fin de mes de `signal` (índice de
precios); se opera en la APERTURA del primer día hábil del mes siguiente, con los precios ajustados
de `bars` (columnas aopen, aclose).
"""
from __future__ import annotations

import pandas as pd

from qr.replication.trades import TRADE_COLUMNS, empty_trades


def month_end_signal(signal: pd.Series, lookback: int = 12) -> pd.Series:
    """True en el último día hábil del mes m si cierre(m) > cierre(m - lookback meses). Índice = fechas de fin de mes."""
    s = signal.dropna()
    me = s.groupby(s.index.to_period("M")).tail(1)
    on = me > me.shift(lookback)
    return on[me.shift(lookback).notna()]


def abs_momentum_trades(bars: pd.DataFrame, signal: pd.Series | None = None, lookback: int = 12,
                        per_month: bool = False) -> pd.DataFrame:
    """Operaciones largas. per_month=True parte cada mes invertido en una operación (revisión mensual
    que cierra y reabre); False une los meses consecutivos en una sola operación."""
    sig = month_end_signal(bars["close"] if signal is None else signal, lookback)
    idx = bars.index
    rows = []
    open_entry = None
    for d, on in sig.items():
        j = idx.searchsorted(d, side="right")      # primer día hábil tras el fin de mes
        if j >= len(idx):
            break
        day = idx[j]
        px = float(bars["aopen"].iloc[j])
        if open_entry is not None and (not on or per_month):
            rows.append((open_entry[0], open_entry[1], day, px, 1, False))
            open_entry = None
        if on and open_entry is None:
            open_entry = (day, px)
    if open_entry is not None and open_entry[0] < idx[-1]:
        rows.append((open_entry[0], open_entry[1], idx[-1], float(bars["aclose"].iloc[-1]), 1, False))
    if not rows:
        return empty_trades()
    out = pd.DataFrame(rows, columns=TRADE_COLUMNS)
    out["side"] = out["side"].astype(int)
    return out
