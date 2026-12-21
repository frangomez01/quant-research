"""[030] Momentum intradía del mercado (Gao, Han, Li y Zhou 2018).

Barras de 30 min con índice = inicio de la barra (UTC). r1 = precio de las 10:00 (cierre de la barra de las
9:30) / cierre de la sesión anterior − 1. A las 15:30 se abre en la dirección de r1 y se cierra al cierre.
Los días sin barra de las 15:30 (sesiones cortas) no operan.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from qr.replication.trades import TRADE_COLUMNS, empty_trades


def session_table(bars30: pd.DataFrame) -> pd.DataFrame:
    ny = bars30.index.tz_convert("America/New_York")
    df = bars30.assign(day=ny.tz_localize(None).normalize(), hm=ny.strftime("%H:%M"))
    first = df[df["hm"] == "09:30"].set_index("day")["close"].rename("p1000")
    last = df[df["hm"] == "15:30"].set_index("day")[["open", "close"]].rename(columns={"open": "p1530", "close": "p1600"})
    close = df.groupby("day")["close"].last().rename("session_close")
    t = pd.concat([first, last, close], axis=1).sort_index()
    t["prev_close"] = t["session_close"].shift(1)
    t["r1"] = t["p1000"] / t["prev_close"] - 1
    t["r13"] = t["p1600"] / t["p1530"] - 1
    return t


def intraday_momentum_trades(bars30: pd.DataFrame, long_only: bool = False,
                             days: pd.DatetimeIndex | None = None) -> pd.DataFrame:
    t = session_table(bars30).dropna(subset=["r1", "p1530", "p1600"])
    if days is not None:
        t = t[t.index.isin(days)]
    side = np.sign(t["r1"]).astype(int)
    if long_only:
        side = side.where(side > 0, 0)
    t = t[side != 0]
    side = side[side != 0]
    if t.empty:
        return empty_trades()
    out = pd.DataFrame({"entry_date": t.index, "entry_px": t["p1530"].to_numpy(), "exit_date": t.index,
                        "exit_px": t["p1600"].to_numpy(), "side": side.to_numpy(), "entry_at_close": False})
    return out[TRADE_COLUMNS].reset_index(drop=True)
