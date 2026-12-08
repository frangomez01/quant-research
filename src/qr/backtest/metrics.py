"""Métricas de rendimiento sobre series de retornos simples diarios."""
from __future__ import annotations

import numpy as np
import pandas as pd


def equity_curve(returns: pd.Series) -> pd.Series:
    return (1 + returns.fillna(0)).cumprod()


def drawdown(returns: pd.Series) -> pd.Series:
    eq = equity_curve(returns)
    return eq / eq.cummax() - 1


def max_drawdown_duration(returns: pd.Series) -> int:
    """Máximo número de periodos bajo el máximo anterior."""
    under = (drawdown(returns) < 0).astype(int).to_numpy()
    best = run = 0
    for u in under:
        run = run + 1 if u else 0
        best = max(best, run)
    return best


def _excess(returns: pd.Series, periods: int, rf) -> pd.Series:
    """rf: float = tasa anual; Series = rf por periodo alineado con returns."""
    r = returns.dropna()
    if isinstance(rf, pd.Series):
        return r - rf.reindex(r.index).fillna(0.0)
    return r - rf / periods


def sharpe(returns: pd.Series, periods: int = 252, rf=0.0) -> float:
    ex = _excess(returns, periods, rf)
    sd = ex.std(ddof=1)
    return float(np.sqrt(periods) * ex.mean() / sd) if sd > 0 else float("nan")


def sortino(returns: pd.Series, periods: int = 252, rf=0.0) -> float:
    ex = _excess(returns, periods, rf)
    dd = np.sqrt((np.minimum(ex, 0) ** 2).mean())
    return float(np.sqrt(periods) * ex.mean() / dd) if dd > 0 else float("nan")


def cagr(returns: pd.Series, periods: int = 252) -> float:
    r = returns.dropna()
    years = len(r) / periods
    return float(equity_curve(r).iloc[-1] ** (1 / years) - 1) if years > 0 else float("nan")


def summary(returns: pd.Series, periods: int = 252, rf=0.0) -> dict:
    r = returns.dropna()
    return {
        "start": str(r.index[0].date()),
        "end": str(r.index[-1].date()),
        "years": round(len(r) / periods, 2),
        "cagr": cagr(r, periods),
        "vol": float(r.std(ddof=1) * np.sqrt(periods)),
        "sharpe": sharpe(r, periods, rf),
        "sortino": sortino(r, periods, rf),
        "max_dd": float(drawdown(r).min()),
        "max_dd_days": max_drawdown_duration(r),
        "skew": float(r.skew()),
        "kurt": float(r.kurt()),
    }


def monthly_var(returns: pd.Series, level: float = 0.95) -> float:
    """VaR histórico mensual (pérdida positiva) al nivel dado."""
    m = (1 + returns.dropna()).groupby(returns.dropna().index.to_period("M")).prod() - 1
    return float(-np.percentile(m, 100 * (1 - level)))


def calmar(returns: pd.Series, periods: int = 252) -> float:
    dd = drawdown(returns).min()
    return float(cagr(returns, periods) / -dd) if dd < 0 else float("nan")
