"""Motor de backtest diario.

Convención temporal (la única fuente de verdad sobre timing del proyecto):
- `targets.loc[t]` son los pesos objetivo calculados con información hasta el CIERRE de t.
- Se ejecutan al cierre de t + delay (delay=1 por defecto: decides por la noche,
  operas al cierre del día siguiente). delay=0 = MOC del mismo cierre (optimista).
- Filas de `targets` totalmente NaN = no rebalancear: los pesos derivan con los precios.
- Lo no invertido (1 - suma de pesos) rinde rf; si la suma > 1 se paga rf por el préstamo.
- El coste se cobra el día de la ejecución: |Δw| * bps / 1e4.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from .metrics import summary


@dataclass
class BacktestResult:
    returns: pd.Series          # neto de costes
    gross: pd.Series            # antes de costes
    costs: pd.Series            # coste cobrado cada día (fracción de equity)
    turnover: pd.Series         # sum |Δw| cada día
    weights: pd.DataFrame       # pesos al cierre de cada día (tras operar)
    rf: pd.Series               # rf por periodo usado
    periods: int = 252
    meta: dict = field(default_factory=dict)

    def summary(self) -> dict:
        out = summary(self.returns, self.periods, rf=self.rf)
        years = len(self.returns) / self.periods
        out.update({
            "turnover_annual": float(self.turnover.sum() / years),
            "cost_drag_annual": float(self.costs.sum() / years),
            "gross_exposure": float(self.weights.abs().sum(axis=1).mean()),
            "net_exposure": float(self.weights.sum(axis=1).mean()),
        })
        return out

    def slice(self, start=None, end=None) -> "BacktestResult":
        sl = slice(start, end)
        return BacktestResult(self.returns.loc[sl], self.gross.loc[sl], self.costs.loc[sl],
                              self.turnover.loc[sl], self.weights.loc[sl], self.rf.loc[sl],
                              self.periods, dict(self.meta))

    @property
    def equity(self) -> pd.Series:
        return (1 + self.returns).cumprod()


def rf_per_period(index: pd.DatetimeIndex, rf_annual: pd.Series | float | None) -> pd.Series:
    """rf de cada periodo (t-1, t] usando días naturales: vale para calendario 5 o 7 días."""
    if rf_annual is None:
        return pd.Series(0.0, index=index)
    if np.isscalar(rf_annual):
        ann = pd.Series(float(rf_annual), index=index)
    else:
        ann = rf_annual.sort_index().reindex(index.union(rf_annual.index)).ffill().reindex(index)
    ann = ann.shift(1)  # el tipo vigente durante el periodo es el del cierre anterior
    dt = index.to_series().diff().dt.days
    out = (ann * dt / 365.0).fillna(0.0)
    out.name = "rf"
    return out


def run_backtest(prices: pd.DataFrame, targets: pd.DataFrame, cost_bps: pd.Series | float = 0.0,
                 rf_annual: pd.Series | float | None = None, delay: int = 1,
                 periods: int = 252) -> BacktestResult:
    if delay < 0:
        raise ValueError("delay < 0 es look-ahead")
    if not prices.index.is_monotonic_increasing or prices.index.has_duplicates:
        raise ValueError("índice de precios no ordenado o con duplicados")
    targets = targets.reindex(index=prices.index, columns=prices.columns)
    exec_t = targets.shift(delay)
    rets = prices.pct_change().fillna(0.0).to_numpy()
    rf = rf_per_period(prices.index, rf_annual)
    rfv = rf.to_numpy()
    bps = (pd.Series(cost_bps, index=prices.columns) if np.isscalar(cost_bps)
           else cost_bps.reindex(prices.columns)).to_numpy(dtype=float)
    if np.isnan(bps).any():
        raise ValueError("faltan costes para algún ticker")

    ex = exec_t.to_numpy()
    has_trade = ~np.isnan(ex).all(axis=1)
    n, k = rets.shape
    w = np.zeros(k)
    gross = np.zeros(n); cost = np.zeros(n); turn = np.zeros(n); W = np.zeros((n, k))
    for i in range(n):
        r = rets[i]
        cash = 1.0 - w.sum()
        g = float(w @ r + cash * rfv[i])
        gross[i] = g
        if 1 + g > 0:
            w = w * (1 + r) / (1 + g)
        if has_trade[i]:
            tgt = np.nan_to_num(ex[i], nan=0.0)
            dw = np.abs(tgt - w)
            turn[i] = dw.sum()
            cost[i] = float(dw @ bps) / 1e4
            w = tgt
        W[i] = w
    idx = prices.index
    net = pd.Series(gross - cost, index=idx, name="net")
    # el primer día no tiene retorno (no hay precio anterior)
    sl = slice(1, None)
    return BacktestResult(
        returns=net.iloc[sl], gross=pd.Series(gross, index=idx).iloc[sl],
        costs=pd.Series(cost, index=idx).iloc[sl], turnover=pd.Series(turn, index=idx).iloc[sl],
        weights=pd.DataFrame(W, index=idx, columns=prices.columns).iloc[sl], rf=rf.iloc[sl],
        periods=periods, meta={"delay": delay},
    )
