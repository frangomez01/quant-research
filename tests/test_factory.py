import subprocess
import textwrap

import numpy as np
import pandas as pd
import pytest

from qr.backtest.checks import LookAheadError
from qr.data import build_rf_store, build_store
from qr.factory import Ledger, load_idea, run_idea
from qr.factory.registry import STRATEGIES, Context
from qr.factory.runner import NotPreregisteredError, check_integrity
from tests.test_data import synth

IDEA = textwrap.dedent("""
    id: "900"
    name: Test vol target
    hypothesis: la vol es persistente
    source: Moreira & Muir 2017
    prediction: no pasa
    strategy: vol_target
    universe: [SPY]
    benchmark: buy_and_hold
    params: {target: 0.15}
    grid: {lookback: [20, 60]}
    walk_forward: {train_years: 3, test_years: 1}
""")


def git(root, *a):
    subprocess.run(["git", "-C", str(root), *a], check=True, capture_output=True)


@pytest.fixture
def repo(tmp_path):
    root = tmp_path / "repo"
    (root / "ideas").mkdir(parents=True)
    git(root, "init", "-q")
    git(root, "config", "user.email", "t@t")
    git(root, "config", "user.name", "t")
    data = tmp_path / "data"
    build_store(synth(tickers=("SPY", "TLT"), start="2012-01-02", end="2024-06-28", seed=7), data)
    build_rf_store(pd.Series(0.01, index=pd.bdate_range("2012-01-02", "2024-06-28")), data)
    return root, data


def test_idea_validation(tmp_path):
    p = tmp_path / "x.yaml"
    p.write_text(IDEA)
    idea = load_idea(p)
    assert idea.n_configs == 2 and idea.configs()[0] == {"target": 0.15, "lookback": 20}
    p.write_text(IDEA.replace("grid: {lookback: [20, 60]}", "grid: {lookback: [5, 10, 20, 40, 60]}"))
    with pytest.raises(ValueError, match="parrilla"):
        load_idea(p)
    p.write_text(IDEA.replace("walk_forward: {train_years: 3, test_years: 1}", ""))
    with pytest.raises(ValueError, match="walk_forward"):
        load_idea(p)


def test_refuses_unregistered_and_modified(repo):
    root, data = repo
    p = root / "ideas" / "900.yaml"
    p.write_text(IDEA)
    with pytest.raises(NotPreregisteredError, match="no está en git"):
        run_idea(p, data, root, n_boot=50, verbose=False)
    git(root, "add", ".")
    git(root, "commit", "-qm", "prereg")
    p.write_text(IDEA.replace("no pasa", "pasa"))
    with pytest.raises(NotPreregisteredError, match="cambios"):
        run_idea(p, data, root, n_boot=50, verbose=False)


def test_run_and_ledger_counts(repo):
    root, data = repo
    p = root / "ideas" / "900.yaml"
    p.write_text(IDEA)
    p2 = root / "ideas" / "901.yaml"
    p2.write_text(IDEA.replace('"900"', '"901"').replace("grid: {lookback: [20, 60]}", "params: {target: 0.15, lookback: 20}")
                  .replace("params: {target: 0.15}\n", "").replace("walk_forward: {train_years: 3, test_years: 1}", ""))
    git(root, "add", ".")
    git(root, "commit", "-qm", "prereg")
    led = Ledger(root / "ideas" / "trials.csv")
    r = run_idea(p, data, root, n_boot=50, verbose=False)
    assert r["n_global"] == 2 and led.n_global() == 2
    run_idea(p, data, root, n_boot=50, verbose=False)   # re-ejecutar no suma
    assert led.n_global() == 2
    r2 = run_idea(p2, data, root, n_boot=50, verbose=False)
    assert r2["n_global"] == 3 and led.n_global() == 3
    run_dir = root / "experiments" / r2["run_id"]
    assert (run_dir / "metrics.json").exists() and (run_dir / "returns.csv").exists()
    assert pd.Timestamp(pd.read_csv(run_dir / "returns.csv", index_col=0).index[-1]) < pd.Timestamp("2024-01-01")


def test_real_ledger_seed():
    from qr.data.store import ROOT
    assert Ledger(ROOT / "ideas" / "trials.csv").n_global() == 18


def _peek_ctx(ctx):
    """Lee el futuro por el contexto: cortar solo los precios no lo detecta."""
    c = ctx.ohlc["close"]["SPY"]
    return lambda px: (c.shift(-2) > c).astype(float).reindex(px.index).to_frame("SPY")


def _peek_month_end(ctx):
    """Señal en el último día del mes sin calendario: solo se sabe viendo el día siguiente."""
    def f(px):
        per = px.index.to_period("M")
        last = np.r_[per[1:] != per[:-1], False]
        return pd.DataFrame({"SPY": np.where(last, 1.0, 0.0)}, index=px.index)
    return f


@pytest.mark.parametrize("fn", [_peek_ctx, _peek_month_end])
def test_factory_rejects_lookahead_before_any_result(repo, monkeypatch, fn):
    root, data = repo
    monkeypatch.setitem(STRATEGIES, "peek", fn)
    p = root / "ideas" / "902.yaml"
    p.write_text(IDEA.replace('"900"', '"902"').replace("strategy: vol_target", "strategy: peek")
                 .replace("params: {target: 0.15}\n", "").replace("grid: {lookback: [20, 60]}\n", "")
                 .replace("walk_forward: {train_years: 3, test_years: 1}", ""))
    git(root, "add", ".")
    git(root, "commit", "-qm", "prereg")
    with pytest.raises(LookAheadError):
        run_idea(p, data, root, n_boot=50, verbose=False)
    assert not (root / "experiments").exists() and not (root / "ideas" / "trials.csv").exists()


@pytest.mark.parametrize("name,params", [
    ("vol_target", {"target": 0.15, "lookback": 20}), ("sma_cross", {"use_adx": True, "fast": 20, "slow": 50}),
    ("turn_of_month", {}), ("xs_momentum", {"formation": "6-0"}), ("rsi_bollinger", {}),
    ("dual_momentum", {"safe": "TLT"}), ("tsmom", {}), ("defensive_portfolio", {})])
def test_registered_strategies_pass_integrity(name, params):
    raw = synth(tickers=("SPY", "TLT", "GLD", "EFA"), start="2015-01-02", end="2020-12-31", seed=3)
    px = raw.pivot(index="date", columns="ticker", values="adj_close")
    ohlc = {f: raw.pivot(index="date", columns="ticker", values=f) for f in ("open", "high", "low", "close")}
    ctx = Context(ohlc=ohlc, extra={"rf_annual": pd.Series(0.01, index=px.index)})
    check_integrity(name, ctx, [params], px, n_cuts=25)
