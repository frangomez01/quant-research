"""[036] Mangas de primas de riesgo y su mezcla por riesgo (RESEARCH_LOG [036]).

Cada manga devuelve los pesos de UNA fecha con datos hasta esa fecha; `risk_premia_portfolio` las
escala a la misma volatilidad, las suma y lleva el total al objetivo. Todo en pesos sobre el capital:
el motor ejecuta en t+1.
"""
from __future__ import annotations

from collections.abc import Sequence

import numpy as np
import pandas as pd

VOL_LB, LONG_LB, PERIODS = 60, 252, 252

TREND = ("SPY", "QQQ", "IWM", "EFA", "EEM", "TLT", "IEF", "GLD", "DBC", "VNQ")
CARRY = ("SPY", "EFA", "EEM", "VNQ", "IEF", "TLT", "LQD", "HYG", "EMB", "FXA", "FXB", "FXC", "FXE")
DEFENSIVE = ("XLP", "XLU", "XLV")
SLEEVES = ("tendencia", "carry", "puts", "defensiva")


def _vol(rets: pd.DataFrame) -> pd.Series:
    return rets.std() * np.sqrt(PERIODS)


def trend_weights(prices: pd.DataFrame, rets: pd.DataFrame) -> pd.Series:
    """Signo del retorno a 252 sesiones, peso ∝ 1/vol, bruto 1. `prices`/`rets` terminan en la fecha de señal."""
    c = list(TREND)
    mom = prices[c].iloc[-1] / prices[c].iloc[-1 - LONG_LB] - 1
    iv = 1.0 / _vol(rets[c].iloc[-VOL_LB:])
    return np.sign(mom) * iv / iv.sum()


def carry_weights(prices: pd.DataFrame, rets: pd.DataFrame, carry: pd.Series, top: int = 4) -> pd.Series:
    """Los `top` mejores por carry/vol, peso ∝ 1/vol; el hueco de un elegido con carry ≤ 0 queda en caja."""
    c = [t for t in CARRY if np.isfinite(prices[t].iloc[-1 - LONG_LB]) and np.isfinite(carry.get(t, np.nan))]
    vol = _vol(rets[c].iloc[-VOL_LB:])
    best = (carry[c] / vol).nlargest(top).index
    iv = 1.0 / vol[best]
    return (iv / iv.sum()).where(carry[best] > 0, 0.0)


def defensive_weights(rets: pd.DataFrame) -> pd.Series:
    """Cesta equiponderada de sectores defensivos menos β·SPY (β de 252 sesiones)."""
    r = rets.iloc[-LONG_LB:]
    basket = r[list(DEFENSIVE)].mean(axis=1)
    beta = basket.cov(r["SPY"]) / r["SPY"].var()
    w = pd.Series(1.0 / len(DEFENSIVE), index=list(DEFENSIVE))
    w["SPY"] = -beta
    return w


def risk_premia_portfolio(carry: pd.DataFrame, sleeves: Sequence[str] = SLEEVES, target_vol: float = 0.10,
                          max_gross: float = 2.0, put_cap: float = 0.5):
    """Mezcla a igual volatilidad. `carry`: dividendos 12m / precio − T-bill, causal, por fecha y ticker."""
    unknown = set(sleeves) - set(SLEEVES)
    if unknown:
        raise ValueError(f"mangas desconocidas: {sorted(unknown)}")

    def f(prices: pd.DataFrame) -> pd.DataFrame:
        rets = prices.pct_change()
        per = prices.index.to_period("M")
        first = np.r_[True, per[1:] != per[:-1]]
        need = sorted({*TREND, *DEFENSIVE})
        out = pd.DataFrame(np.nan, index=prices.index, columns=prices.columns)
        for i in np.flatnonzero(first):
            if i < LONG_LB or prices[need].iloc[i - LONG_LB].isna().any() or rets["PUT"].iloc[max(0, i - VOL_LB + 1): i + 1].isna().any():
                continue
            p, r = prices.iloc[: i + 1].iloc[-LONG_LB - 1:], rets.iloc[: i + 1].iloc[-LONG_LB:]
            cov = r.iloc[-VOL_LB:].fillna(0.0).cov().to_numpy() * PERIODS

            def vol(w: np.ndarray) -> float:
                return float(np.sqrt(w @ cov @ w))

            total = np.zeros(prices.shape[1])
            for s in sleeves:
                if s == "tendencia":
                    w = trend_weights(p, r)
                elif s == "carry":
                    w = carry_weights(p, r, carry.loc[prices.index[i]])
                elif s == "puts":
                    w = pd.Series({"PUT": 1.0})
                else:
                    w = defensive_weights(r)
                w = w.reindex(prices.columns).fillna(0.0).to_numpy()
                if vol(w) > 0:  # manga entera en caja: no ocupa riesgo
                    total += w / vol(w)
            gross = np.abs(total).sum()
            if gross > 0:
                total = total * min(target_vol / vol(total), max_gross / gross)
            j = prices.columns.get_loc("PUT")
            total[j] = min(total[j], put_cap)
            out.iloc[i] = total
        return out
    return f
