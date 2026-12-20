"""[005] Cartera defensiva (roadmap v1, fase 5): cartera defensiva pre-registrada vs EW mensual."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from qr.backtest.costs import cost_vector
from qr.backtest.engine import run_backtest
from qr.backtest.metrics import calmar, monthly_var
from qr.data import UNIVERSE, load_prices, load_rf
from qr.data.store import DATA_DIR, ROOT
from qr.studies.e004_baselines import _slice
from qr.strategies.base import periodic_rebalance
from qr.strategies.portfolio import defensive_portfolio
from qr.validation import validate
from qr.validation.bootstrap import bootstrap_max_dd_diff
from qr.validation.report import to_jsonable

REPORTS_DIR = ROOT / "reports"
N_TRIALS = 13


def run(data_dir: Path = DATA_DIR, reports_dir: Path = REPORTS_DIR, universe=UNIVERSE,
        n_boot: int = 2000, **load_kw) -> int:
    rf = load_rf(data_dir)
    etfs = [t for t, c in universe.items() if c != "crypto"]
    px = load_prices(etfs, data_dir=data_dir, **load_kw)
    costs = cost_vector(etfs)
    strat = defensive_portfolio()
    tg = strat(px)
    start = tg.dropna(how="all").index[0]
    s = _slice(run_backtest(px, tg, costs, rf), start)
    b = _slice(run_backtest(px, periodic_rebalance(freq="M")(px), costs, rf), start)

    v = validate(s, b, n_trials=N_TRIALS, n_boot=n_boot)
    v["benchmark_summary"] = b.summary()
    v["dd_ratio_vs_bench"] = v["summary"]["max_dd"] / v["benchmark_summary"]["max_dd"]
    v["dd_diff_bootstrap"] = bootstrap_max_dd_diff(s.returns, b.returns, n_boot)
    for k, r in (("strategy", s), ("benchmark", b)):
        v[f"{k}_var_monthly_95"] = monthly_var(r.returns)
        v[f"{k}_calmar"] = calmar(r.returns)
    sec_ok = v["dd_ratio_vs_bench"] <= 0.6 and v["dd_diff_bootstrap"]["ci_low"] > 0
    v["secondary_verdict"] = "PASA" if sec_ok else "NO PASA"
    yearly = pd.DataFrame({
        "estrategia": (1 + s.returns).groupby(s.returns.index.year).prod() - 1,
        "EW": (1 + b.returns).groupby(b.returns.index.year).prod() - 1,
        "exposicion": s.weights.sum(axis=1).groupby(s.weights.index.year).mean(),
    })
    v["yearly"] = yearly.round(4).to_dict("index")

    reports_dir.mkdir(parents=True, exist_ok=True)
    path = reports_dir / "e005_defensive_portfolio.json"
    path.write_text(json.dumps(to_jsonable(v), indent=2, default=str))
    yearly.to_csv(reports_dir / "e005_defensive_yearly.csv")

    S, B, vb, dd = v["summary"], v["benchmark_summary"], v["vs_benchmark"], v["dd_diff_bootstrap"]
    print(f"Periodo {S['start']} -> {S['end']} ({S['years']} años), N={N_TRIALS}\n")
    print(f"{'':14s}{'Defensiva':>11s}{'EW mensual':>12s}")
    for lab, k, fmt in (("CAGR", "cagr", "{:.1%}"), ("Vol", "vol", "{:.1%}"), ("Sharpe", "sharpe", "{:.2f}"),
                        ("MaxDD", "max_dd", "{:.1%}"), ("Turnover/año", "turnover_annual", "{:.2f}"),
                        ("Exposición", "net_exposure", "{:.2f}")):
        print(f"{lab:14s}{fmt.format(S[k]):>11s}{fmt.format(B[k]):>12s}")
    print(f"{'Calmar':14s}{v['strategy_calmar']:>11.2f}{v['benchmark_calmar']:>12.2f}")
    print(f"{'VaR mes 95%':14s}{v['strategy_var_monthly_95']:>11.1%}{v['benchmark_var_monthly_95']:>12.1%}")
    print(f"\nΔSharpe {vb['diff']:+.2f} IC95% [{vb['ci_low']:+.2f}, {vb['ci_high']:+.2f}]  DSR {v['dsr']:.2f}")
    print(f"ΔMaxDD (bootstrap, + = cae menos) mediana {dd['diff_median']:+.1%} IC95% [{dd['ci_low']:+.1%}, {dd['ci_high']:+.1%}]")
    print(f"Ratio MaxDD {v['dd_ratio_vs_bench']:.2f}")
    print(f"\nPrimario (alpha): {v['verdict']}")
    print(f"Secundario (riesgo): {v['secondary_verdict']}")
    with pd.option_context("display.float_format", "{:.1%}".format):
        print("\nPor año:\n" + yearly.to_string())
    print(f"\nOK -> {path}")
    return 0
