"""[031] Deriva nocturna: comprar al cierre (MOC) y vender en la apertura siguiente (MOO), todos los días."""
from __future__ import annotations

import pandas as pd

from qr.replication.trades import TRADE_COLUMNS, empty_trades


def overnight_trades(bars: pd.DataFrame) -> pd.DataFrame:
    if len(bars) < 2:
        return empty_trades()
    out = pd.DataFrame({
        "entry_date": bars.index[:-1], "entry_px": bars["aclose"].to_numpy()[:-1],
        "exit_date": bars.index[1:], "exit_px": bars["aopen"].to_numpy()[1:],
        "side": 1, "entry_at_close": True,
    })[TRADE_COLUMNS]
    return out


def night_day_split(bars: pd.DataFrame) -> pd.DataFrame:
    """Retorno de noche (cierre anterior → apertura) y de día (apertura → cierre); componen el de B&H."""
    night = bars["aopen"] / bars["aclose"].shift(1) - 1
    day = bars["aclose"] / bars["aopen"] - 1
    return pd.DataFrame({"night": night, "day": day}).dropna()
