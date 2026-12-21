"""[019c] Ruptura del rango de las 6 primeras horas del día de servidor (reel de italian_founder).

Regla publicada: a las 06:00 hora del servidor, máximo y mínimo de las 6 últimas barras horarias. Orden stop
de compra en el máximo y de venta en el mínimo; la primera que se ejecuta cancela la otra (OCO). Stop en el
lado contrario del rango. Cierre a las 21:00.

Implementación (RESEARCH_LOG [019]):
- Hora del servidor = Nueva York + 7 h (GMT+2/+3 con el horario de verano de EE. UU.). `shift_hours` mueve
  ese reloj para la sensibilidad de ±1 h.
- Barras horarias bid y ask, con índice = inicio de la barra en UTC. El rango se mide sobre el bid (lo que
  muestran los gráficos de MetaTrader). La compra se activa cuando el ask toca el máximo y la venta cuando el
  bid toca el mínimo; los stops, al revés. Si una barra salta el nivel, se ejecuta en su apertura.
- Una operación al día como máximo. Cuando en la misma barra se tocan la entrada y el stop, se supone lo peor
  (stop ejecutado). Si se tocan las dos entradas en la misma barra, se entra por el lado más cercano a la
  apertura y se supone que el otro lado salta el stop.
- Salida a las 21:00 servidor en la apertura de esa barra (bid para cerrar largos, ask para cortos).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from qr.replication.trades import TRADE_COLUMNS, empty_trades


def server_time(index_utc: pd.DatetimeIndex, shift_hours: int = 0) -> pd.DatetimeIndex:
    ny = index_utc.tz_convert("America/New_York").tz_localize(None)
    return ny + pd.Timedelta(hours=7 + shift_hours)


def range_breakout_trades(bid: pd.DataFrame, ask: pd.DataFrame, n_bars: int = 6, start_hour: int = 6,
                          end_hour: int = 21, slip: float = 0.0, shift_hours: int = 0) -> pd.DataFrame:
    """bid/ask: OHLC horario con el mismo índice UTC. slip: deslizamiento en unidades de precio por orden stop.

    entry_date / exit_date = fecha del día de servidor (normalizada), para encajar con el motor diario.
    """
    df = bid.join(ask, lsuffix="_b", rsuffix="_a", how="inner").sort_index()
    st = server_time(df.index, shift_hours)
    df["day"], df["hour"] = st.normalize(), st.hour
    rows = []
    for day, g in df.groupby("day", sort=True):
        if day.weekday() >= 5:
            continue
        rng = g[(g["hour"] >= start_hour - n_bars) & (g["hour"] < start_hour)]
        if len(rng) < n_bars:
            continue
        H, L = rng["high_b"].max(), rng["low_b"].min()
        if not H > L:
            continue
        sess = g[(g["hour"] >= start_hour) & (g["hour"] < end_hour)]
        close_bar = g[g["hour"] == end_hour]
        side, entry = 0, np.nan
        exit_px = np.nan
        for b in sess.itertuples():
            if side == 0:
                up, dn = b.high_a >= H, b.low_b <= L
                if not (up or dn):
                    continue
                if up and dn:   # las dos en la misma barra: la más cercana a la apertura y stop por el otro lado
                    side = 1 if (H - b.open_a) <= (b.open_b - L) else -1
                    entry = (max(H, b.open_a) + slip) if side == 1 else (min(L, b.open_b) - slip)
                    exit_px = (L - slip) if side == 1 else (H + slip)
                    break
                side = 1 if up else -1
                entry = (max(H, b.open_a) + slip) if side == 1 else (min(L, b.open_b) - slip)
                # stop en la misma barra de entrada: se supone ejecutado
                if side == 1 and b.low_b <= L:
                    exit_px = L - slip
                    break
                if side == -1 and b.high_a >= H:
                    exit_px = H + slip
                    break
                continue
            if side == 1 and b.low_b <= L:
                exit_px = min(L, b.open_b) - slip
                break
            if side == -1 and b.high_a >= H:
                exit_px = max(H, b.open_a) + slip
                break
        if side == 0:
            continue
        if np.isnan(exit_px):
            if len(close_bar):
                exit_px = close_bar["open_b"].iloc[0] if side == 1 else close_bar["open_a"].iloc[0]
            elif len(sess):
                exit_px = sess["close_b"].iloc[-1] if side == 1 else sess["close_a"].iloc[-1]
            else:
                continue
        rows.append((day, float(entry), day, float(exit_px), side, False))
    if not rows:
        return empty_trades()
    out = pd.DataFrame(rows, columns=TRADE_COLUMNS)
    out["side"] = out["side"].astype(int)
    return out
