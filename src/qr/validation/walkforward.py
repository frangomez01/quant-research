"""Walk-forward con reoptimización: en cada fold se elige el mejor parámetro SOLO con
datos de train y se aplica al test siguiente. La serie OOS concatenada es lo único que cuenta."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Iterable

import numpy as np
import pandas as pd

from qr.backtest.engine import BacktestResult, run_backtest
from qr.backtest.metrics import sharpe

from .splits import Fold


@dataclass
class WalkForwardResult:
    oos: BacktestResult
    folds: pd.DataFrame            # parámetros elegidos y Sharpe IS/OOS por fold
    trial_sharpes: pd.DataFrame    # Sharpe IS de cada combinación en cada fold
    n_trials: int


def walk_forward_backtest(prices: pd.DataFrame, factory: Callable[..., Callable], grid: list[dict],
                          folds: Iterable[Fold], cost_bps=0.0, rf_annual=None, delay: int = 1,
                          periods: int = 252) -> WalkForwardResult:
    folds = list(folds)
    oos_targets = pd.DataFrame(np.nan, index=prices.index, columns=prices.columns)
    rows, trials = [], []
    kw = {"cost_bps": cost_bps, "rf_annual": rf_annual, "delay": delay, "periods": periods}
    for k, f in enumerate(folds):
        px_tr = prices.loc[: f.train_end]   # incluye historia previa como calentamiento
        scores = []
        for p in grid:
            res = run_backtest(px_tr, factory(**p)(px_tr), **kw)
            scores.append(sharpe(res.returns.loc[f.train_start:], periods, rf=res.rf))
        trials.append(scores)
        best = 0 if np.all(np.isnan(scores)) else int(np.nanargmax(scores))
        px_te = prices.loc[: f.test_end]
        tg = factory(**grid[best])(px_te)
        window = tg.loc[f.test_start: f.test_end].copy()
        window.iloc[0] = tg.loc[: f.test_start].ffill().iloc[-1]  # los nuevos params entran ya
        oos_targets.loc[window.index] = window.to_numpy()
        rows.append({"fold": k, "train_start": f.train_start.date(), "train_end": f.train_end.date(),
                     "test_start": f.test_start.date(), "test_end": f.test_end.date(),
                     "params": grid[best], "sharpe_is": scores[best]})
    last = folds[-1].test_end
    full = run_backtest(prices.loc[:last], oos_targets.loc[:last], **kw)
    s0 = folds[0].test_start
    oos = BacktestResult(full.returns.loc[s0:], full.gross.loc[s0:], full.costs.loc[s0:],
                         full.turnover.loc[s0:], full.weights.loc[s0:], full.rf.loc[s0:], periods,
                         {"walk_forward": True, "delay": delay})
    for r in rows:
        sl = slice(pd.Timestamp(r["test_start"]), pd.Timestamp(r["test_end"]))
        r["sharpe_oos"] = sharpe(oos.returns.loc[sl], periods, rf=oos.rf)
    trial_df = pd.DataFrame(trials, columns=[str(p) for p in grid])
    return WalkForwardResult(oos, pd.DataFrame(rows), trial_df, len(grid))
