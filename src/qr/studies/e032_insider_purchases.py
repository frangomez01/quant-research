"""[032] Compras oportunistas de insiders (Form 4) como estudio de eventos.

Pre-registro en RESEARCH_LOG [032]. Cartera en tiempo calendario: entrada en la apertura del día
hábil siguiente a la fecha de presentación, salida en el cierre 21 sesiones después, peso igual
entre posiciones abiertas, costes de Abdi-Ranaldo + comisión + slippage en cada lado.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

HOLD = 21
COMM = 5e-4
SLIP = 5e-4
MIN_HALF_SPREAD = 5e-4


# ------------------------------------------------------------------ precios

def unadjusted_close(close: pd.Series, splits: pd.Series | None) -> pd.Series:
    """Yahoo da el cierre ajustado por splits; lo devuelve al precio real de cada fecha."""
    if splits is None or len(splits) == 0:
        return close
    sp = splits[splits > 0]
    f = pd.Series(1.0, index=close.index)
    for d, r in sp.items():
        f[close.index < d] *= r
    return close * f


def abdi_ranaldo_half_spread(h: pd.Series, l: pd.Series, c: pd.Series, window: int = 21) -> pd.Series:
    """Medio spread relativo (Abdi y Ranaldo 2017), causal: usa días hasta t inclusive."""
    eta = (np.log(h) + np.log(l)) / 2
    lc = np.log(c)
    prod = (lc.shift(1) - eta.shift(1)) * (lc.shift(1) - eta)  # (c_{t-1}-η_{t-1})(c_{t-1}-η_t)
    s2 = 4 * prod.rolling(window, min_periods=window // 2).mean()
    return np.sqrt(s2.clip(lower=0)) / 2


@dataclass
class Px:
    open: pd.Series
    high: pd.Series
    low: pd.Series
    close: pd.Series
    adj: pd.Series
    raw_close: pd.Series
    half_spread: pd.Series


def make_px(df: pd.DataFrame, splits: pd.Series | None) -> Px:
    df = df.dropna(subset=["Open", "High", "Low", "Close", "Adj Close"])
    df = df[(df["Open"] > 0) & (df["Close"] > 0) & (df["Low"] > 0) & (df["Adj Close"] > 0)]
    hs = abdi_ranaldo_half_spread(df["High"], df["Low"], df["Close"])
    return Px(df["Open"], df["High"], df["Low"], df["Close"], df["Adj Close"],
              unadjusted_close(df["Close"], splits), hs)


# ------------------------------------------------------------------ eventos → trayectorias

def event_path(px: Px, filing_date: pd.Timestamp, hold: int = HOLD, cost_mult: float = 1.0):
    """Retornos diarios de la posición (bruto y neto) desde la apertura de t+1 hasta el cierre de t+hold.

    Devuelve (fechas, bruto, neto, info) o None si no hay datos suficientes.
    """
    idx = px.close.index
    i0 = idx.searchsorted(filing_date, side="right")  # primer día hábil > fecha de presentación
    if i0 + hold > len(idx) or i0 < 1:
        return None
    days = idx[i0:i0 + hold]
    adj = px.adj
    gross = np.empty(hold)
    # día de entrada: de la apertura al cierre (el ajuste por dividendo del mismo día es despreciable)
    gross[0] = px.close.iloc[i0] / px.open.iloc[i0] - 1
    a = adj.iloc[i0 - 1:i0 + hold].to_numpy()
    gross[1:] = a[2:] / a[1:-1] - 1
    hs = px.half_spread.iloc[i0 - 1]
    hs = MIN_HALF_SPREAD if not np.isfinite(hs) else max(hs, MIN_HALF_SPREAD)
    side = cost_mult * (hs + COMM + SLIP)
    net = gross.copy()
    net[0] = (1 + gross[0]) * (1 - side) - 1
    net[-1] = (1 + gross[-1]) * (1 - side) - 1
    info = {"entry": days[0], "half_spread": hs, "cost_side": side,
            "prev_raw_close": float(px.raw_close.iloc[i0 - 1])}
    return days, gross, net, info


def calendar_portfolio(paths: list[tuple[pd.DatetimeIndex, np.ndarray]], index: pd.DatetimeIndex) -> pd.DataFrame:
    """Peso igual entre posiciones abiertas cada día. Devuelve ret (0 sin posiciones) y n."""
    s = pd.Series(0.0, index=index)
    n = pd.Series(0, index=index)
    for days, r in paths:
        pos = index.get_indexer(days)
        ok = pos >= 0
        s.iloc[pos[ok]] += r[ok]
        n.iloc[pos[ok]] += 1
    ret = (s / n.replace(0, np.nan)).fillna(0.0)
    return pd.DataFrame({"ret": ret, "n": n})


# ------------------------------------------------------------------ inferencia

def newey_west_t(x: pd.Series, lags: int = 20) -> tuple[float, float]:
    """Media y t de Newey-West (Bartlett)."""
    v = np.asarray(x.dropna(), float)
    T = len(v)
    mu = v.mean()
    e = v - mu
    s = e @ e / T
    for k in range(1, lags + 1):
        w = 1 - k / (lags + 1)
        s += 2 * w * (e[k:] @ e[:-k]) / T
    se = np.sqrt(s / T)
    return float(mu), float(mu / se) if se > 0 else float("nan")


def car_table(cum: pd.DataFrame, horizons=(5, 21, 63)) -> dict:
    out = {}
    for h in horizons:
        col = f"car{h}"
        if col in cum:
            v = cum[col].dropna()
            out[col] = {"mean": float(v.mean()), "median": float(v.median()),
                        "t_naive": float(v.mean() / v.std(ddof=1) * np.sqrt(len(v))), "n": int(len(v))}
    return out
