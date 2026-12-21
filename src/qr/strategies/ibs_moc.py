"""[035] IBS con señal calculada antes del corte de órdenes al cierre y ejecución en la subasta (MOC).

IBS_s = (P_s - L_s) / (H_s - L_s), con P_s el cierre de la última barra de 5 min terminada en el minuto s
y H_s, L_s el máximo y el mínimo de la sesión regular HASTA s. `minutes_before` cuenta desde el cierre
oficial: 15 = 15:45 ET en sesión normal y 12:45 en media sesión.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

NY = "America/New_York"
REGULAR, HALF = 16 * 60, 13 * 60      # minuto del cierre
OPEN = 9 * 60 + 30


def session_frame(bars: pd.DataFrame) -> pd.DataFrame:
    """Añade fecha de sesión, minuto de FIN de la barra (ET) y minuto del cierre de esa sesión."""
    t = bars.index.tz_convert(NY)
    b = bars.assign(date=t.tz_localize(None).normalize(), end=t.hour * 60 + t.minute + 5)
    b = b[(b["end"] > OPEN) & (b["end"] <= REGULAR)]
    # la media sesión está anunciada de antemano: deducirla de la última barra no es look-ahead
    b["session_close"] = np.where(b.groupby("date")["end"].transform("max") <= HALF, HALF, REGULAR)
    return b


def quality(b: pd.DataFrame) -> pd.DataFrame:
    """Por sesión: barras presentes, esperadas y si está completa (≥ 95% de barras y barra final presente)."""
    g = b.groupby("date")
    q = pd.DataFrame({"n": g.size(), "last": g["end"].max(), "session_close": g["session_close"].first()})
    q["expected"] = (q["session_close"] - OPEN) // 5
    q["ok"] = (q["n"] >= 0.95 * q["expected"]) & (q["last"] == q["session_close"])
    q["bar_close"] = g["close"].last()
    return q


def ibs_at(b: pd.DataFrame, minutes_before: int) -> pd.Series:
    """IBS por sesión usando solo barras terminadas `minutes_before` minutos antes del cierre."""
    s = b[b["end"] <= b["session_close"] - minutes_before]
    g = s.groupby("date")
    hi, lo, px = g["high"].max(), g["low"].min(), g["close"].last()
    rng = hi - lo
    return ((px - lo) / rng).where(rng > 0).rename(f"ibs_{minutes_before}")


def targets(ibs: pd.Series, index: pd.DatetimeIndex, entry: float = 0.20, exit: float = 0.50,
            name: str = "QQQ") -> pd.DataFrame:
    """Pesos al cierre de cada sesión (NaN = sin cambios). Sin señal ese día, se mantiene lo que haya.

    Se usan con `run_backtest(..., delay=0)`: la señal es anterior al cierre en el que se ejecuta.
    """
    x = ibs.reindex(index).to_numpy()
    out = np.full(len(index), np.nan)
    pos = 0
    out[0] = 0.0
    for i, v in enumerate(x):
        if np.isnan(v):
            continue
        new = 1 if (pos == 0 and v < entry) else 0 if (pos == 1 and v > exit) else pos
        if new != pos:
            out[i] = pos = new
    return pd.DataFrame({name: out}, index=index)
