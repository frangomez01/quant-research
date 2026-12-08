import numpy as np
import pandas as pd
import pytest

from qr.backtest.checks import assert_no_lookahead
from qr.backtest.engine import run_backtest
from qr.strategies.baselines import sma_cross, tsmom, vol_target
from qr.strategies.indicators import adx


def px(n=1500, k=3, seed=0, mu=0.0003):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2010-01-01", periods=n)
    return pd.DataFrame(100 * np.cumprod(1 + rng.normal(mu, 0.01, (n, k)), axis=0),
                        index=idx, columns=[f"A{i}" for i in range(k)])


def ohlc(p, seed=1):
    rng = np.random.default_rng(seed)
    h = p * (1 + np.abs(rng.normal(0, 0.005, p.shape)))
    lo = p * (1 - np.abs(rng.normal(0, 0.005, p.shape)))
    return {"high": h, "low": lo, "close": p}


@pytest.mark.parametrize("strat", [
    vol_target(20), vol_target(60, max_lev=1.5), tsmom(6), tsmom(12, "invvol"), sma_cross(20, 50),
])
def test_no_lookahead(strat):
    assert_no_lookahead(strat, px())


def test_sma_adx_no_lookahead():
    p = px(k=1)
    assert_no_lookahead(sma_cross(20, 50, ohlc(p)), p)


def test_vol_target_weight():
    p = px(k=1)
    w = vol_target(20, target=0.15, max_lev=10)(p).dropna()
    # vol diaria 1% -> anual ~15.9% -> peso ~0.94
    assert w.iloc[:, 0].median() == pytest.approx(0.15 / (0.01 * np.sqrt(252)), rel=0.1)
    assert (vol_target(20, 0.15, 1.0)(p).dropna() <= 1.0).all().all()


def test_tsmom_follows_trend():
    idx = pd.bdate_range("2010-01-01", periods=800)
    p = pd.DataFrame({"UP": np.linspace(100, 200, 800), "DOWN": np.linspace(200, 100, 800)}, index=idx)
    w = tsmom(6)(p).dropna()
    assert (w["UP"] == 0.5).all() and (w["DOWN"] == 0).all()
    wi = tsmom(6, "invvol")(p).dropna()
    assert (wi.sum(axis=1) <= 1 + 1e-12).all()


def test_adx_range_and_trend():
    idx = pd.bdate_range("2010-01-01", periods=300)
    c = pd.DataFrame({"T": np.linspace(100, 300, 300)}, index=idx)
    a = adx(c * 1.002, c * 0.998, c, 14).dropna()
    assert ((a >= 0) & (a <= 100)).all().all()
    assert a.iloc[-1, 0] > 50  # tendencia limpia -> ADX alto


def test_sma_long_flat_only():
    p = px(k=1)
    w = sma_cross(20, 50)(p)
    assert set(np.unique(w.to_numpy())) <= {0.0, 1.0}
    res = run_backtest(p, w, cost_bps=3.0)
    assert res.weights.max().max() <= 1.0
