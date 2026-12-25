import numpy as np
import pandas as pd
import pytest

from qr.backtest.engine import BacktestResult
from qr.validation import (bootstrap_sharpe, bootstrap_sharpe_diff, dsr, empirical_p_value,
                           expected_max_sharpe, is_oos_split, psr, random_timing_sharpes,
                           sharpe_se, validate, walk_forward, walk_forward_backtest)
from qr.validation.bootstrap import stationary_indices

T = 252 * 10


def rets(sr_annual=0.0, n=T, seed=0, vol=0.01):
    rng = np.random.default_rng(seed)
    mu = sr_annual / np.sqrt(252) * vol
    return pd.Series(rng.normal(mu, vol, n), index=pd.bdate_range("2005-01-03", periods=n))


def test_sharpe_se_matches_simulation():
    rng = np.random.default_rng(0)
    x = rng.normal(0.0, 1.0, (4000, T))
    srs = x.mean(1) / x.std(1, ddof=1)
    assert srs.std() == pytest.approx(sharpe_se(0.0, T), rel=0.05)


def test_psr_null_rejects_5_percent():
    """Deliverable: 1000 estrategias sin edge -> PSR > 0.95 en ~5%."""
    rng = np.random.default_rng(1)
    x = rng.normal(0, 0.01, (1000, T))
    p = np.array([psr(row) for row in x])
    assert 0.03 < np.mean(p > 0.95) < 0.07


def test_best_of_1000_null_strategies_is_deflated():
    rng = np.random.default_rng(2)
    x = rng.normal(0, 0.01, (1000, T))
    srs = x.mean(1) / x.std(1, ddof=1)
    best = x[np.argmax(srs)]
    assert psr(best) > 0.99            # parece buenísima aislada...
    assert np.sqrt(252) * srs.max() > 0.8
    assert dsr(best, n_trials=1000, var_trials=srs.var()) < 0.95   # ...pero es lo esperable por azar


def test_expected_max_sharpe_matches_simulation():
    rng = np.random.default_rng(3)
    x = rng.normal(0, 1, (300, 100, 500))
    srs = x.mean(2) / x.std(2, ddof=1)
    emp = srs.max(1).mean()
    assert expected_max_sharpe(100, srs.var()) == pytest.approx(emp, rel=0.08)


def test_real_edge_survives_deflation():
    r = rets(sr_annual=1.2, n=252 * 15, seed=4)
    assert dsr(r, n_trials=20) > 0.95
    b = bootstrap_sharpe(r, n_boot=500)
    assert b["ci_low"] > 0


def test_stationary_indices_block_length():
    ix = stationary_indices(5000, 50, mean_block=20, seed=0)
    breaks = (np.diff(ix, axis=1) != 1).mean()
    assert breaks == pytest.approx(1 / 20, rel=0.15)
    assert ix.min() >= 0 and ix.max() < 5000


def test_bootstrap_diff_identical_is_zero():
    r = rets(0.5)
    d = bootstrap_sharpe_diff(r, r, n_boot=200)
    assert d["diff"] == 0 and d["ci_low"] == 0 and d["ci_high"] == 0


def test_bootstrap_ci_covers_true_sharpe():
    hits = 0
    for s in range(40):
        b = bootstrap_sharpe(rets(0.5, seed=100 + s), n_boot=300, mean_block=5, seed=s)
        hits += b["ci_low"] <= 0.5 <= b["ci_high"]
    assert hits / 40 >= 0.85


def test_random_timing_null_centered_and_pvalue():
    r = rets(0.0, seed=5)
    r = r - r.mean()  # la nula se centra en el Sharpe REALIZADO del activo, no en 0
    null = random_timing_sharpes(r, n=500, mean_hold=20)
    assert abs(np.nanmean(null)) < 0.1
    assert empirical_p_value(10.0, null) == pytest.approx(1 / 501)
    assert 0.3 < empirical_p_value(0.0, null) < 0.7


def test_splits_no_overlap_and_ordered():
    idx = pd.bdate_range("2000-01-03", "2020-12-31")
    f = is_oos_split(idx, "2015-01-01")
    assert f.train_end < f.test_start == pd.Timestamp("2015-01-01")
    folds = list(walk_forward(idx, train_years=5, test_years=2))
    assert len(folds) >= 7
    for a, b in zip(folds, folds[1:]):
        assert a.train_end < a.test_start and a.test_end < b.test_start
    anch = list(walk_forward(idx, 5, 2, anchored=True))
    assert all(f.train_start == idx[0] for f in anch)


def test_walk_forward_never_sees_future():
    rng = np.random.default_rng(6)
    idx = pd.bdate_range("2005-01-03", periods=252 * 12)
    px = pd.DataFrame({"A": 100 * np.cumprod(1 + rng.normal(0.0003, 0.01, len(idx)))}, index=idx)
    seen = []

    def factory(lb):
        def strat(p):
            seen.append(p.index[-1])
            return np.sign(p.pct_change(lb)).fillna(0.0).clip(lower=0)
        return strat

    folds = list(walk_forward(idx, 4, 2))
    wf = walk_forward_backtest(px, factory, [{"lb": 20}, {"lb": 120}], folds, cost_bps=3.0)
    # durante la selección (2 llamadas por fold) solo se ven datos hasta train_end
    for k, f in enumerate(folds):
        assert all(d <= f.train_end for d in seen[3 * k: 3 * k + 2])
    assert wf.oos.returns.index[0] == folds[0].test_start
    assert len(wf.folds) == len(folds) and wf.n_trials == 2


def test_verdict_requires_positive_last_third():
    from qr.validation.report import last_third_sharpe, verdict
    r = pd.Series(np.r_[np.tile([0.02, -0.01], 300), np.tile([0.01, -0.02], 150)])
    assert last_third_sharpe(r) < 0 < last_third_sharpe(-r)
    assert np.isnan(last_third_sharpe(pd.Series(0.0, index=range(90))))
    ok = {"dsr": 0.99, "n_trials": 1, "last_third_sharpe": 0.1, "vs_benchmark": {"ci_low": 0.1, "ci_high": 1.0}}
    assert verdict(ok) == "PASA"
    for bad in (-0.1, 0.0, float("nan")):
        assert "último tercio" in verdict({**ok, "last_third_sharpe": bad})


def test_option_sellers_must_survive_a_crash():
    rng = np.random.default_rng(0)
    idx = pd.bdate_range("2008-01-01", periods=2520)
    def result(x):
        r = pd.Series(x, index=idx)
        z = r * 0
        return BacktestResult(r, r, z, z, z.to_frame("x"), z)
    strat, bench = result(rng.normal(0.0003, 0.0015, 2520)), result(rng.normal(0.0002, 0.01, 2520))
    flat = pd.Series(0.0, index=idx)
    assert validate(strat, bench, n_trials=20, n_boot=200)["verdict"] == "PASA"
    with pytest.raises(ValueError, match="obligatorio"):
        validate(strat, bench, sells_options=True)
    with pytest.raises(ValueError, match="cubrir"):
        validate(strat, bench, n_boot=50, sells_options=True, crash_loss=flat.iloc[1:])
    small, big = flat.copy(), flat.copy()
    small.iloc[700], big.iloc[700] = 0.02, 0.60
    ok = validate(strat, bench, n_trials=20, n_boot=200, sells_options=True, crash_loss=small)
    ko = validate(strat, bench, n_trials=20, n_boot=200, sells_options=True, crash_loss=big)
    assert ok["verdict"] == "PASA" and ok["crash_test"]["day"] == str(idx[700].date())
    assert "desplome" in ko["verdict"]
