"""[002] Motor (roadmap v1, fase 2): benchmarks pasados por el motor real (t+1, costes, rf)."""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from qr.backtest.checks import assert_no_lookahead
from qr.backtest.costs import cost_vector
from qr.backtest.engine import run_backtest
from qr.data import UNIVERSE, load_prices, load_rf
from qr.data.store import DATA_DIR, ROOT
from qr.strategies.base import buy_and_hold, periodic_rebalance

REPORTS_DIR = ROOT / "reports"
COLS = ["start", "end", "cagr", "vol", "sharpe", "max_dd", "turnover_annual", "cost_drag_annual"]


def run(data_dir: Path = DATA_DIR, reports_dir: Path = REPORTS_DIR, universe=UNIVERSE, **load_kw) -> int:
    try:
        rf = load_rf(data_dir)
    except FileNotFoundError:
        print("Falta data/processed/rf.parquet: ejecuta antes `python scripts/download_data.py`.")
        return 1
    etfs = [t for t, c in universe.items() if c != "crypto"]
    px = load_prices(etfs, data_dir=data_dir, **load_kw)
    costs = cost_vector(etfs)
    spy = px[["SPY"]]

    cases = {
        "SPY B&H": (spy, buy_and_hold()),
        "EW B&H (sin rebalanceo)": (px, buy_and_hold()),
        "EW mensual": (px, periodic_rebalance(freq="M")),
        "EW trimestral": (px, periodic_rebalance(freq="Q")),
        "EW diario": (px, periodic_rebalance(freq="D")),
    }
    rows = {}
    for name, (p, strat) in cases.items():
        assert_no_lookahead(strat, p)
        res = run_backtest(p, strat(p), cost_bps=costs[p.columns], rf_annual=rf)
        rows[name] = res.summary()
    # sensibilidad a costes del caso más caro
    for mult in (0.0, 3.0):
        res = run_backtest(px, periodic_rebalance(freq="D")(px), cost_bps=cost_vector(etfs, mult), rf_annual=rf)
        rows[f"EW diario, costes x{mult:g}"] = res.summary()
    # mismo SPY con rf=0 para ver cuánto infla el Sharpe
    rows["SPY B&H (rf=0)"] = run_backtest(spy, buy_and_hold()(spy), cost_bps=costs[["SPY"]]).summary()

    table = pd.DataFrame(rows).T
    reports_dir.mkdir(parents=True, exist_ok=True)
    out = reports_dir / "e002_engine.csv"
    table.to_csv(out)
    rf_mean = rf.loc[px.index[0]:px.index[-1]].mean()
    print(f"Periodo {px.index[0].date()} -> {px.index[-1].date()}, rf medio {rf_mean:.2%}, ejecución t+1")
    with pd.option_context("display.float_format", "{:.4f}".format, "display.width", 160):
        print(table[COLS].to_string())
    print(f"OK -> {out}")
    return 0
