"""Tests del informe estándar (fase 0.1)."""
import json

import numpy as np
import pandas as pd

from qr.backtest.engine import run_backtest
from qr.reports import ReportInput, comparison_table, standard_report
from qr.strategies.base import buy_and_hold


def _prices(n=1500, seed=0):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2010-01-01", periods=n)
    r = 0.0003 + 0.01 * rng.standard_normal((n, 2))
    return pd.DataFrame(100 * np.exp(np.cumsum(r, axis=0)), index=idx, columns=["A", "B"])


def test_standard_report_writes_all(tmp_path):
    px = _prices()
    first = px.index.to_series().groupby(px.index.to_period("M")).transform("min") == px.index
    half = pd.DataFrame(0.5, index=px.index, columns=px.columns)
    half[~first.to_numpy()] = np.nan
    res = run_backtest(px, half, cost_bps=3.0)
    bench = run_backtest(px, buy_and_hold()(px), cost_bps=3.0)
    stress = run_backtest(px, half, cost_bps=9.0)
    inp = ReportInput(id="999a", name="mitad invertida", hypothesis="ninguna", res=res, bench=bench, n_trials=10,
                      prices=px, stress=stress, oos_start="2013-01-01", notes=["sintético"])
    r = standard_report(inp, tmp_path, n_boot=200)
    for f in ("report.md", "report.json", "equity_dd.png", "annual.png"):
        assert (tmp_path / f).exists()
    md = (tmp_path / "report.md").read_text()
    assert "Veredicto" in md and "N = 10" in md and "| OOS |" in md and "| IS |" in md
    j = json.loads((tmp_path / "report.json").read_text())
    assert set(j["tabla"]) == {"completo", "IS", "OOS"}
    assert 0 <= j["dsr"] <= 1
    assert j["estres"]["sharpe"] < r["tabla"]["completo"]["estrategia"]["sharpe"] + 1e-9
    t = comparison_table([r])
    assert t.loc[0, "id"] == "999a" and t.loc[0, "veredicto"] in ("PASA", "NO")


def test_benchmark_against_itself_does_not_pass(tmp_path):
    px = _prices(seed=3)
    bench = run_backtest(px, buy_and_hold()(px), cost_bps=3.0)
    r = standard_report(ReportInput(id="999b", name="B&H", hypothesis="", res=bench, bench=bench, n_trials=1),
                        tmp_path, n_boot=200, make_figures=False)
    assert abs(r["delta_sharpe"]["diff"]) < 1e-12
    assert r["veredicto"].startswith("NO PASA")
