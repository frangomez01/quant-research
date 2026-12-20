"""[003] Validación (roadmap v1, fase 3): la validación aplicada a los benchmarks (no consume pruebas de estrategia)."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from qr.backtest.costs import cost_vector
from qr.backtest.engine import run_backtest
from qr.data import UNIVERSE, load_prices, load_rf
from qr.data.store import DATA_DIR, ROOT
from qr.strategies.base import buy_and_hold, periodic_rebalance
from qr.validation import expected_max_sharpe, random_timing_sharpes, validate
from qr.validation.report import to_jsonable

REPORTS_DIR = ROOT / "reports"


def run(data_dir: Path = DATA_DIR, reports_dir: Path = REPORTS_DIR, universe=UNIVERSE,
        n_boot: int = 2000, n_null: int = 1000, **load_kw) -> int:
    rf = load_rf(data_dir)
    etfs = [t for t, c in universe.items() if c != "crypto"]
    px = load_prices(etfs, data_dir=data_dir, **load_kw)
    costs = cost_vector(etfs)
    spy = run_backtest(px[["SPY"]], buy_and_hold()(px[["SPY"]]), costs[["SPY"]], rf)
    ew = run_backtest(px, periodic_rebalance(freq="M")(px), costs, rf)

    out = {"spy_bh": validate(spy, n_boot=n_boot), "ew_monthly_vs_spy": validate(ew, spy, n_boot=n_boot)}

    ex = spy.returns - spy.rf
    null = {}
    for hold in (5, 20, 60):
        s = random_timing_sharpes(ex, n=n_null, mean_hold=hold)
        null[f"hold_{hold}d"] = dict(zip(["p05", "p50", "p95", "p99"], np.nanpercentile(s, [5, 50, 95, 99]).round(3)))
    out["null_random_timing_spy"] = null

    T = len(ex)
    out["dsr_threshold_annual_sharpe"] = {
        f"N={n}": round(expected_max_sharpe(n, 1 / (T - 1)) * np.sqrt(252), 3) for n in (1, 10, 100, 1000)}

    reports_dir.mkdir(parents=True, exist_ok=True)
    path = reports_dir / "e003_validation.json"
    path.write_text(json.dumps(to_jsonable(out), indent=2, default=str))

    b, e = out["spy_bh"], out["ew_monthly_vs_spy"]
    print(f"Periodo {ex.index[0].date()} -> {ex.index[-1].date()} ({T} días)\n")
    print("SPY B&H")
    print(f"  Sharpe {b['bootstrap_sharpe']['sharpe']:.2f}  IC95% [{b['bootstrap_sharpe']['ci_low']:.2f}, "
          f"{b['bootstrap_sharpe']['ci_high']:.2f}]  PSR(>0) {b['psr_vs_0']:.3f}  "
          f"MinTRL {b['min_track_record_years']:.1f} años")
    m = b["bootstrap_max_dd"]
    print(f"  MaxDD histórico {b['summary']['max_dd']:.0%}; bootstrap mediana {m['max_dd_median']:.0%}, "
          f"rango 95% [{m['max_dd_worst']:.0%}, {m['max_dd_best']:.0%}]")
    v = e["vs_benchmark"]
    print("EW mensual vs SPY")
    print(f"  ΔSharpe {v['diff']:+.2f}  IC95% [{v['ci_low']:+.2f}, {v['ci_high']:+.2f}]  P(Δ<=0) {v['p_le_0']:.2f}")
    print("Nula: timing aleatorio long/flat sobre SPY (Sharpe anual, percentiles)")
    for k, q in null.items():
        print(f"  {k:9s} p50 {q['p50']:.2f}  p95 {q['p95']:.2f}  p99 {q['p99']:.2f}")
    print("Sharpe anual que hay que superar solo por haber probado N variantes (DSR, sin edge):")
    print("  " + "  ".join(f"{k}: {x:.2f}" for k, x in out["dsr_threshold_annual_sharpe"].items()))
    print(f"OK -> {path}")
    return 0
