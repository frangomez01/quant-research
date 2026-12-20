"""[004] Baselines (roadmap v1, fase 4): baselines pre-registradas (RESEARCH_LOG [004]) con walk-forward y validación."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from qr.backtest.costs import cost_vector
from qr.backtest.engine import BacktestResult, run_backtest
from qr.backtest.metrics import sharpe
from qr.data import UNIVERSE, load_prices, load_rf
from qr.data.store import DATA_DIR, ROOT, load_ohlc
from qr.strategies.base import buy_and_hold, periodic_rebalance
from qr.strategies.baselines import sma_cross, tsmom, vol_target
from qr.validation import empirical_p_value, random_timing_sharpes, validate, walk_forward, walk_forward_backtest
from qr.validation.report import to_jsonable

REPORTS_DIR = ROOT / "reports"
N_TRIALS = 12  # global, fijado en el pre-registro


def _slice(res: BacktestResult, start) -> BacktestResult:
    return BacktestResult(res.returns.loc[start:], res.gross.loc[start:], res.costs.loc[start:],
                          res.turnover.loc[start:], res.weights.loc[start:], res.rf.loc[start:],
                          res.periods, res.meta)


def _family(name, prices, factory, grid, bench_strat, rf, costs, train_years, test_years,
            n_boot, null_timing: bool, n_null: int) -> dict:
    folds = list(walk_forward(prices.index, train_years, test_years))
    wf = walk_forward_backtest(prices, factory, grid, folds, cost_bps=costs, rf_annual=rf)
    s0 = wf.oos.returns.index[0]
    bench = _slice(run_backtest(prices, bench_strat(prices), costs, rf), s0)
    v = validate(wf.oos, bench, n_trials=N_TRIALS, n_boot=n_boot)
    v["benchmark_summary"] = bench.summary()
    v["dd_ratio_vs_bench"] = v["summary"]["max_dd"] / v["benchmark_summary"]["max_dd"]
    # sensibilidad: cada combinación fija sobre el mismo periodo OOS (no se usa para elegir)
    sens = {}
    for p in grid:
        r = _slice(run_backtest(prices, factory(**p)(prices), costs, rf), s0)
        sens[str(p)] = {"sharpe": sharpe(r.returns, r.periods, rf=r.rf), "max_dd": r.summary()["max_dd"]}
    v["fixed_params_oos"] = sens
    v["folds"] = wf.folds.assign(params=wf.folds["params"].astype(str)).to_dict("records")
    if null_timing:
        ex = bench.returns - bench.rf
        null = random_timing_sharpes(ex, n=n_null, mean_hold=20)
        v["null_p95"] = float(np.nanpercentile(null, 95))
        v["null_p_value"] = empirical_p_value(v["bootstrap_sharpe"]["sharpe"], null)
    v["name"] = name
    return v


def run(data_dir: Path = DATA_DIR, reports_dir: Path = REPORTS_DIR, universe=UNIVERSE,
        train_years: float = 5, test_years: float = 1, n_boot: int = 2000, n_null: int = 1000,
        **load_kw) -> int:
    rf = load_rf(data_dir)
    kw = {"data_dir": data_dir, **load_kw}
    etfs = [t for t, c in universe.items() if c != "crypto"]
    spy = load_prices(["SPY"], **kw)
    ohlc = load_ohlc(["SPY"], **kw)
    px = load_prices(etfs, **kw)
    c_spy, c_etf = cost_vector(["SPY"]), cost_vector(etfs)
    common = dict(rf=rf, train_years=train_years, test_years=test_years, n_boot=n_boot, n_null=n_null)

    res = {
        "4a_vol_target": _family(
            "Vol targeting SPY", spy, vol_target,
            [{"lookback": lb, "max_lev": ml} for lb in (20, 60) for ml in (1.0, 1.5)],
            buy_and_hold(), costs=c_spy, null_timing=False, **common),
        "4b_tsmom": _family(
            "TSMOM 10 ETFs", px, tsmom,
            [{"lookback_months": lb, "weighting": w} for lb in (6, 12) for w in ("equal", "invvol")],
            periodic_rebalance(freq="M"), costs=c_etf, null_timing=False, **common),
        "4c_sma": _family(
            "SMA / SMA+ADX SPY", spy,
            lambda fast, slow, use_adx: sma_cross(fast, slow, ohlc if use_adx else None),
            [{"fast": f, "slow": s, "use_adx": a} for a in (False, True) for f, s in ((20, 50), (50, 200))],
            buy_and_hold(), costs=c_spy, null_timing=True, **common),
    }

    reports_dir.mkdir(parents=True, exist_ok=True)
    path = reports_dir / "e004_baselines.json"
    path.write_text(json.dumps(to_jsonable(res), indent=2, default=str))

    rows = []
    for k, v in res.items():
        s, b, vb = v["summary"], v["benchmark_summary"], v["vs_benchmark"]
        rows.append({"familia": k, "oos": f"{s['start'][:7]}→{s['end'][:7]}",
                     "sharpe": s["sharpe"], "bench_sharpe": b["sharpe"], "dSharpe": vb["diff"],
                     "dS_ci_lo": vb["ci_low"], "dS_ci_hi": vb["ci_high"], "dsr": v["dsr"],
                     "max_dd": s["max_dd"], "bench_dd": b["max_dd"], "cagr": s["cagr"],
                     "bench_cagr": b["cagr"], "turnover": s["turnover_annual"],
                     "exposure": s["net_exposure"]})
    t = pd.DataFrame(rows).set_index("familia")
    t.to_csv(reports_dir / "e004_baselines.csv")
    with pd.option_context("display.float_format", "{:.2f}".format, "display.width", 200):
        print(t.to_string())
    for k, v in res.items():
        print(f"\n{k}: {v['verdict']}")
        cnt = pd.Series([f["params"] for f in v["folds"]]).value_counts()
        print(f"  params elegidos en {len(v['folds'])} folds:", "; ".join(f"{p} x{n}" for p, n in cnt.items()))
        print("  OOS con params fijos:", "; ".join(f"{p}: S={x['sharpe']:.2f} DD={x['max_dd']:.0%}"
                                                   for p, x in v["fixed_params_oos"].items()))
        if "null_p95" in v:
            print(f"  nula timing aleatorio: p95={v['null_p95']:.2f}, p-valor={v['null_p_value']:.3f}")
    print(f"\nOK -> {path}")
    return 0
