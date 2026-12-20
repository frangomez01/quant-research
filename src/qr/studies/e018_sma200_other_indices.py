"""[018] SMA200 en QQQ, IWM, EFA y EEM contra su cesta equiponderada (RESEARCH_LOG [018])."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from qr.backtest.costs import cost_vector
from qr.backtest.engine import rf_per_period, run_backtest
from qr.data import load_prices, load_rf
from qr.data.store import ROOT
from qr.studies import e014_aggressive as e14
from qr.studies.e017_leverage_aversion import equal_weight_monthly
from qr.validation.bootstrap import bootstrap_sharpe_diff
from qr.validation.report import to_jsonable
from qr.validation.stats import dsr

N_TRIALS = 39
TICKERS = ["QQQ", "IWM", "EFA", "EEM"]


def sma200_sleeves(prices: pd.DataFrame, n: int = 200) -> pd.DataFrame:
    """1/k por activo si cierre > SMA(n), si no 0. Rebalanceo el primer día de mes y al cambiar alguna señal."""
    sma = prices.rolling(n).mean()
    on = (prices > sma).astype(float).where(sma.notna().all(axis=1), np.nan)
    w = on / prices.shape[1]
    per = prices.index.to_period("M")
    first = pd.Series(np.r_[True, per[1:] != per[:-1]], index=prices.index)
    change = on.ne(on.shift(1)).any(axis=1)
    return w.where((first | change) & on.notna().all(axis=1))


def _sharpe(x: pd.Series, rf: pd.Series) -> float:
    e = x - rf
    return float(np.sqrt(252) * e.mean() / e.std())


def run(reports_dir: Path = ROOT / "reports", n_boot: int = 1000) -> int:
    rf_ann = load_rf()
    px = load_prices(TICKERS)
    tg = sma200_sleeves(px)
    start = tg.dropna(how="all").index[0]
    costs = cost_vector(TICKERS)
    s = run_backtest(px, tg, costs, rf_ann).slice(start)
    b = run_backtest(px, equal_weight_monthly(px), costs, rf_ann).slice(start)
    rf_d = rf_per_period(px.index, rf_ann).reindex(s.returns.index)
    v = e14.evaluate("018 SMA200 4 índices", s.returns.iloc[1:], b.returns.iloc[1:], rf_d, n_boot)
    v.pop("equity_L")
    v["dsr"] = float(dsr(s.returns - rf_d, N_TRIALS))
    v["dsharpe"] = bootstrap_sharpe_diff(s.returns - rf_d, b.returns - rf_d, n_boot)
    v["exposicion"] = float(s.weights.sum(axis=1).mean())
    v["por_activo"] = {}
    for t in TICKERS:
        one = px[[t]]
        sma = one.rolling(200).mean()
        tg1 = (one > sma).astype(float).where(sma.notna())
        r1 = run_backtest(one, tg1, cost_vector([t]), rf_ann).slice(start).returns
        bb = one[t].pct_change().reindex(r1.index)
        rr = rf_d.reindex(r1.index)
        sh = lambda x: float(np.sqrt(252) * (x - rr).mean() / (x - rr).std())
        v["por_activo"][t] = {"sharpe": sh(r1), "sharpe_bh": sh(bb),
                              "maxdd": float(e14.max_dd(r1.to_numpy())[0]), "maxdd_bh": float(e14.max_dd(bb.fillna(0).to_numpy())[0])}
    reports_dir.mkdir(parents=True, exist_ok=True)
    (reports_dir / "e018_sma200_other_indices.json").write_text(
        json.dumps(to_jsonable(v), indent=2, default=str, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(to_jsonable({k: x for k, x in v.items() if k != "criterios"}), indent=1, default=str, ensure_ascii=False))
    print(v["criterios"])
    return 0
