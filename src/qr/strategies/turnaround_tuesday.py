"""[019b] Turnaround Tuesday (reel de italian_founder).

Regla publicada: el lunes, desde las 01:05 hora del servidor, comprar la primera vez que el precio esté por
debajo de su media de 25 días. Vender el martes a las 23:10 hora del servidor. Sin stop ni objetivo.

Implementación con barras diarias de futuros (RESEARCH_LOG [019]):
- Hora del servidor GMT+2/+3 con el horario de verano de EE. UU.: las 01:05 del lunes son las 18:05 del
  domingo en Nueva York, la apertura de la sesión de futuros que Yahoo etiqueta como lunes. Las 23:10 del
  martes son las 16:10 de Nueva York: se aproxima con el cierre de la barra del martes.
- La media es la de los `n` últimos cierres diarios completos (hasta el viernes) y no cambia durante el lunes.
- Entrada: a la apertura si el lunes abre por debajo de la media; si abre por encima y el mínimo la perfora,
  a la media (el precio tuvo que pasar por ella). Si el lunes no hay sesión, no hay operación.
- Salida: cierre del martes; si el martes no hay sesión, cierre de la siguiente sesión.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from qr.replication.trades import TRADE_COLUMNS, empty_trades


def turnaround_tuesday_trades(bars: pd.DataFrame, n: int = 25, entry_weekday: int = 0,
                              exit_weekday: int = 1) -> pd.DataFrame:
    """Columnas usadas: open, low, close (sin ajustar, para la señal) y aopen, alow, aclose (para la P&L).

    En futuros los dos juegos coinciden. Con ETF, el nivel de la media se traslada al precio ajustado
    con el factor del día.
    """
    idx = bars.index
    sma = bars["close"].rolling(n).mean().shift(1)          # hasta el cierre anterior: sin look-ahead
    o, lo = bars["open"].to_numpy(), bars["low"].to_numpy()
    f = (bars["aclose"] / bars["close"]).to_numpy()
    s = sma.to_numpy()
    wd = idx.weekday
    rows = []
    for i in np.flatnonzero(wd == entry_weekday):
        if np.isnan(s[i]):
            continue
        if o[i] < s[i]:
            px = o[i]
        elif lo[i] < s[i]:
            px = s[i]
        else:
            continue
        # salida: primera sesión con día de la semana >= exit_weekday dentro de la misma semana, o la siguiente
        j = i + 1
        while j < len(idx) and idx[j].weekday() < exit_weekday and (idx[j] - idx[i]).days < 7:
            j += 1
        if j >= len(idx):
            break
        rows.append((idx[i], px * f[i], idx[j], float(bars["aclose"].iloc[j]), 1, False))
    if not rows:
        return empty_trades()
    out = pd.DataFrame(rows, columns=TRADE_COLUMNS)
    out["side"] = out["side"].astype(int)
    return out
