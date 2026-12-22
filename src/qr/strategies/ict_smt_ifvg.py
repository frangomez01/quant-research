"""[033] ICT "bias + SMT + IFVG": detección de señales sobre velas de 1 minuto.

Solo señales y entradas: no calcula resultados (eso es la fase 1). Las ambigüedades del enunciado
están resueltas en RESEARCH_LOG [033], escritas antes de ver ninguna señal.

El corto es el largo aplicado a los precios cambiados de signo, así que la simetría es exacta.
Los tiempos marcan el INICIO de la vela, como en IBKR y Yahoo; una vela se conoce a su cierre.
"""
from __future__ import annotations

from dataclasses import dataclass
from itertools import pairwise

import numpy as np
import pandas as pd

NY = "America/New_York"
OHLC = ["open", "high", "low", "close"]
SETUP_COLUMNS = ["session", "side", "t_pivot", "t_pierce", "t_known", "t_extreme", "stop",
                 "t_fvg", "entry", "t_inversion", "t_fill"]


@dataclass(frozen=True)
class Params:
    pivot: int = 5            # velas a cada lado
    match: int = 5            # distancia máxima entre pivotes de NQ y ES
    smt_window: int = 5       # velas tras la perforación en las que ES debe aguantar
    fvg_atr: float = 0.25     # tamaño mínimo del FVG en ATR
    atr: int = 14
    fvg_lookback: int = 30    # velas previas al mínimo
    inversion_window: int = 30
    order_valid: int = 15
    tick: float = 0.25
    smt: bool = True          # False: ablación B, basta con que NQ perfore su pivote
    open_minute: int = 9 * 60 + 30    # primera vela en la que se puede entrar (ET)
    close_minute: int = 11 * 60 + 30  # primera vela en la que ya no

BASE = Params()


def session_of(index: pd.DatetimeIndex) -> pd.DatetimeIndex:
    """Sesión Globex: de 18:00 ET a 17:00 ET, con la fecha del día en que termina."""
    ny = index.tz_convert(NY).tz_localize(None)
    return (ny + pd.Timedelta(hours=6)).normalize()


def pivot_lows(low: np.ndarray, k: int) -> np.ndarray:
    """Índices p con low[p] estrictamente menor que las k velas de cada lado. Se conocen en p + k."""
    n = len(low)
    if n < 2 * k + 1:
        return np.array([], dtype=int)
    w = np.lib.stride_tricks.sliding_window_view(low, 2 * k + 1)
    others = np.delete(w, k, axis=1).min(axis=1)
    return np.flatnonzero(w[:, k] < others) + k


def atr(high: np.ndarray, low: np.ndarray, close: np.ndarray, n: int) -> np.ndarray:
    """Media simple del rango verdadero de las últimas n velas; NaN hasta tener n."""
    prev = np.r_[np.nan, close[:-1]]
    tr = np.fmax(high - low, np.fmax(np.abs(high - prev), np.abs(low - prev)))
    return pd.Series(tr).rolling(n).mean().to_numpy()


def smt_lows(nq_low: np.ndarray, es_low: np.ndarray, p: Params) -> list[tuple[int, int]]:
    """SMT alcistas como (pivote de NQ, vela que lo perfora). Se conocen en perforación + smt_window."""
    k, n = p.pivot, len(nq_low)
    piv, es_piv = pivot_lows(nq_low, k), pivot_lows(es_low, k)
    out = []
    for a, q in enumerate(piv):
        # q es el último pivote desde que se confirma hasta que se confirma el siguiente (inclusive:
        # al empezar la vela piv[a+1]+k el nuevo aún no existe)
        last = min(piv[a + 1] + k if a + 1 < len(piv) else n - 1, n - 1)
        hit = np.flatnonzero(nq_low[q + 1:last + 1] < nq_low[q])
        if not len(hit):
            continue
        t = q + 1 + hit[0]
        end = t + p.smt_window
        if end >= n:
            continue
        if not p.smt:
            out.append((int(q), int(t)))
            continue
        cand = es_piv[(np.abs(es_piv - q) <= p.match) & (es_piv + k < t)]
        if not len(cand):
            continue
        e = min(cand, key=lambda x: (abs(x - q), -x))
        if es_low[e + 1:end + 1].min() >= es_low[e]:
            out.append((int(q), int(t)))
    return out


def bearish_fvgs(high: np.ndarray, low: np.ndarray, close: np.ndarray, p: Params) -> np.ndarray:
    """Índices i (tercera vela) con low[i-2] - high[i] > 0 y >= fvg_atr * ATR[i]. Se conocen en i."""
    if len(low) < 3:
        return np.array([], dtype=int)
    gap = np.r_[np.nan, np.nan, low[:-2] - high[2:]]
    a = atr(high, low, close, p.atr)
    with np.errstate(invalid="ignore"):
        return np.flatnonzero((gap > 0) & (gap >= p.fvg_atr * a))


def _long_setups(nq: np.ndarray, es: np.ndarray, minute: np.ndarray, p: Params) -> list[dict]:
    """Una sesión. nq, es: matrices (velas, OHLC). Los campos posteriores quedan en None si no ocurren."""
    _, high, low, close = nq.T
    n = len(low)
    fvgs = bearish_fvgs(high, low, close, p)
    out = []
    for q, t in smt_lows(low, es[:, 2], p):
        known = t + p.smt_window
        m = t + int(np.argmin(low[t:known + 1]))
        s = {"pivot": q, "pierce": t, "known": known, "extreme": m, "stop": low[m] - p.tick,
             "fvg": None, "entry": np.nan, "inversion": None, "fill": None}
        out.append(s)
        leg = q + int(np.argmax(high[q:m + 1]))
        start = min(m - p.fvg_lookback, leg)
        for i in fvgs[(fvgs >= start) & (fvgs <= m)][::-1]:
            if close[i + 1:known + 1].max(initial=-np.inf) <= low[i - 2]:   # aún sin invertir
                s["fvg"], s["entry"] = int(i), low[i - 2]
                break
        if s["fvg"] is None:
            continue
        for j in range(known + 1, min(known + p.inversion_window, n - 1) + 1):
            if low[j] <= s["stop"]:
                break
            if close[j] > s["entry"]:
                s["inversion"] = j
                break
        if s["inversion"] is None:
            continue
        for x in range(s["inversion"] + 1, min(s["inversion"] + p.order_valid, n - 1) + 1):
            if p.open_minute <= minute[x] < p.close_minute:
                if low[x] <= s["entry"] - p.tick + 1e-9:
                    s["fill"] = x
                    break
            elif low[x] <= s["stop"]:
                break
    return out


def align(nq: pd.DataFrame, es: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Solo los minutos presentes en los dos: así contar velas significa lo mismo en ambos."""
    idx = nq.index.intersection(es.index).sort_values()
    return nq.loc[idx, OHLC], es.loc[idx, OHLC]


def find_setups(nq: pd.DataFrame, es: pd.DataFrame, p: Params = BASE) -> pd.DataFrame:
    """Todas las SMT de cada sesión, en los dos sentidos y sin filtro de bias, con lo que las sigue."""
    nq, es = align(nq, es)
    idx = nq.index
    ses = session_of(idx)
    ny = idx.tz_convert(NY)
    minute = np.asarray(ny.hour * 60 + ny.minute)
    A, B = nq.to_numpy(float), es.to_numpy(float)
    rows = []
    cuts = np.flatnonzero(np.r_[True, ses[1:] != ses[:-1], True]) if len(idx) else np.array([0])
    for a, b in pairwise(cuts):
        for side in (1, -1):
            x, y = A[a:b], B[a:b]
            if side < 0:
                x, y = -x[:, [0, 2, 1, 3]], -y[:, [0, 2, 1, 3]]
            for s in _long_setups(x, y, minute[a:b], p):
                def at(key, s=s, a=a):
                    return idx[a + s[key]] if s[key] is not None else pd.NaT
                rows.append([ses[a], side, at("pivot"), at("pierce"), at("known"), at("extreme"), side * s["stop"],
                             at("fvg"), side * s["entry"], at("inversion"), at("fill")])
    out = pd.DataFrame(rows, columns=SETUP_COLUMNS)
    for c in SETUP_COLUMNS:
        if c.startswith("t_"):
            out[c] = pd.to_datetime(out[c], utc=True)
    return out.sort_values(["t_pierce", "side"], ignore_index=True)


def daily_bias(daily_close: pd.Series, sessions: pd.DatetimeIndex, n: int = 20) -> pd.Series:
    """+1 si el último cierre anterior a la sesión supera su SMA(n); -1 si está por debajo; 0 si es
    igual o no hay historia."""
    c = daily_close.dropna().sort_index()
    sign = np.sign(c - c.rolling(n).mean()).fillna(0.0)
    pos = c.index.searchsorted(pd.DatetimeIndex(sessions), side="left") - 1
    return pd.Series([int(sign.iloc[i]) if i >= 0 else 0 for i in pos], index=pd.DatetimeIndex(sessions))


def entries(setups: pd.DataFrame, bias: pd.Series | None) -> pd.DataFrame:
    """Entradas ejecutables: a favor del bias (None = sin filtro) y la primera de cada sesión."""
    s = setups[setups["t_fill"].notna()]
    if bias is not None:
        s = s[s["side"].to_numpy() == bias.reindex(s["session"]).fillna(0).to_numpy()]
    s = s.sort_values(["t_fill", "t_known"], ascending=[True, False])
    return s.drop_duplicates("session").reset_index(drop=True)
