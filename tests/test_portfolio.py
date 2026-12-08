import numpy as np
import pandas as pd
import pytest

from qr.backtest.checks import assert_no_lookahead
from qr.backtest.metrics import calmar, monthly_var
from qr.strategies.portfolio import defensive_portfolio
from qr.validation.bootstrap import bootstrap_max_dd_diff


def px(n=1200, k=4, seed=0, mu=0.0003, sig=0.01):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2010-01-01", periods=n)
    return pd.DataFrame(100 * np.cumprod(1 + rng.normal(mu, sig, (n, k)), axis=0),
                        index=idx, columns=[f"A{i}" for i in range(k)])


def test_no_lookahead():
    assert_no_lookahead(defensive_portfolio(), px())


def test_scales_to_target_and_caps():
    p = px(sig=0.03)  # vol alta -> se escala a la baja
    w = defensive_portfolio(target_vol=0.10)(p).dropna(how="all")
    assert (w.sum(axis=1) < 1).all() and (w.sum(axis=1) <= 1 + 1e-12).all()
    lo = defensive_portfolio(target_vol=0.10)(px(sig=0.001)).dropna(how="all")
    assert (lo.sum(axis=1) <= 1 + 1e-12).all()  # sin apalancamiento aunque la vol sea baja


def test_trend_filter_drops_losers():
    idx = pd.bdate_range("2010-01-01", periods=600)
    rng = np.random.default_rng(1)
    noise = rng.normal(0, 0.005, (600, 2))
    p = pd.DataFrame({"UP": np.linspace(100, 200, 600) * (1 + noise[:, 0]),
                      "DOWN": np.linspace(200, 100, 600) * (1 + noise[:, 1])}, index=idx)
    w = defensive_portfolio()(p).dropna(how="all")
    assert (w["DOWN"] == 0).all() and (w["UP"] > 0).all()


def test_monthly_var_and_calmar():
    idx = pd.bdate_range("2020-01-01", periods=252 * 3)
    r = pd.Series(0.0, index=idx)
    r[r.index.day <= 7] = -0.01
    assert monthly_var(r) > 0
    assert np.isnan(calmar(pd.Series(0.001, index=idx)))


def test_dd_diff_sign():
    rng = np.random.default_rng(2)
    idx = pd.bdate_range("2010-01-01", periods=2000)
    a = pd.Series(rng.normal(0.0003, 0.01, 2000), index=idx)
    d = bootstrap_max_dd_diff(a * 0.5, a, n_boot=200)
    assert d["ci_low"] > 0  # la mitad de exposición cae menos siempre
