"""Motor con ejecución en la APERTURA de t+1 (el de `engine.py` ejecuta a un cierre).

Convención:
- `targets.loc[t]` usa información hasta el cierre de t y se ejecuta en la apertura de t+1.
- NaN en un activo = no tocarlo: su peso deriva con el precio (en `engine.py`, NaN parcial = 0).
- Noche (cierre -> apertura): pesos antiguos, y la liquidez cobra rf. Día (apertura -> cierre): pesos nuevos.
- Exposición total <= `max_gross`: si una compra la supera, se recorta la compra, nunca lo ya abierto.
- Coste al operar: |Δw| * bps / 1e4 sobre el capital en la apertura.

El núcleo simula muchas sendas a la vez (S, n, k) para que los controles aleatorios pasen por el mismo
código que la estrategia.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .engine import BacktestResult, rf_per_period


def simulate_open(open_: np.ndarray, close: np.ndarray, targets: np.ndarray, bps: np.ndarray,
                  rf: np.ndarray, max_gross: float = 1.0) -> dict[str, np.ndarray]:
    """open_, close: (n, k). targets: (S, n, k). Devuelve net, gross, cost, turnover (S, n) y weights (S, n, k)."""
    S, n, k = targets.shape
    prev = np.vstack([np.full((1, k), np.nan), close[:-1]])
    night = np.nan_to_num(open_ / prev - 1)
    day = np.nan_to_num(close / open_ - 1)
    w = np.zeros((S, k))
    out = {x: np.zeros((S, n)) for x in ("net", "gross", "cost", "turnover")}
    W = np.zeros((S, n, k))
    for i in range(n):
        g1 = w @ night[i] + (1 - w.sum(axis=1)) * rf[i]
        w = w * (1 + night[i]) / (1 + g1)[:, None]
        cost = turn = 0.0
        if i > 0:
            tgt = targets[:, i - 1]
            trade = np.isfinite(tgt)
            if trade.any():
                if (trade & ~np.isfinite(open_[i])).any():
                    raise ValueError(f"orden sin precio de apertura en la fila {i}")
                new = np.where(trade, tgt, w)
                buys = np.clip(new - w, 0, None)
                excess = np.clip(new.sum(axis=1) - max_gross, 0, None)
                tot = buys.sum(axis=1)
                cut = np.divide(np.minimum(excess, tot), tot, out=np.zeros(S), where=tot > 0)
                new = new - buys * cut[:, None]
                dw = np.abs(new - w)
                turn, cost, w = dw.sum(axis=1), dw @ bps / 1e4, new
        g2 = w @ day[i]
        out["gross"][:, i] = (1 + g1) * (1 + g2) - 1
        out["net"][:, i] = (1 + g1) * (1 - cost) * (1 + g2) - 1
        out["cost"][:, i], out["turnover"][:, i] = cost, turn
        w = w * (1 + day[i]) / (1 + g2)[:, None]
        W[:, i] = w
    return {**out, "weights": W}


def run_backtest_open(open_: pd.DataFrame, close: pd.DataFrame, targets: pd.DataFrame,
                      cost_bps: float = 0.0, rf_annual: pd.Series | float | None = None,
                      max_gross: float = 1.0, periods: int = 252) -> BacktestResult:
    if not close.index.is_monotonic_increasing or close.index.has_duplicates:
        raise ValueError("índice de precios no ordenado o con duplicados")
    ix, cols = close.index, close.columns
    rf = rf_per_period(ix, rf_annual)
    r = simulate_open(open_.reindex(index=ix, columns=cols).to_numpy(float), close.to_numpy(float),
                      targets.reindex(index=ix, columns=cols).to_numpy(float)[None],
                      np.full(len(cols), float(cost_bps)), rf.to_numpy(), max_gross)
    s = {x: pd.Series(r[x][0], index=ix, name=x).iloc[1:] for x in ("net", "gross", "cost", "turnover")}
    return BacktestResult(returns=s["net"], gross=s["gross"], costs=s["cost"], turnover=s["turnover"],
                          weights=pd.DataFrame(r["weights"][0], index=ix, columns=cols).iloc[1:],
                          rf=rf.iloc[1:], periods=periods, meta={"execution": "next_open"})
