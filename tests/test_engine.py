import numpy as np
import pandas as pd
import pytest

from qr.backtest.checks import LookAheadError, assert_no_lookahead
from qr.backtest.engine import rf_per_period, run_backtest
from qr.backtest.metrics import sharpe
from qr.strategies.base import buy_and_hold, periodic_rebalance


def gbm(n=2000, k=2, seed=0, mu=0.0003, sig=0.01):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2010-01-01", periods=n)
    r = rng.normal(mu, sig, (n, k))
    return pd.DataFrame(100 * np.cumprod(1 + r, axis=0), index=idx, columns=list("ABCDEFG"[:k]))


def test_buy_and_hold_matches_price_return_without_costs():
    px = gbm(k=1)
    res = run_backtest(px, buy_and_hold()(px), delay=0)
    total = (1 + res.returns).prod() - 1
    assert total == pytest.approx(px.iloc[-1, 0] / px.iloc[0, 0] - 1, rel=1e-10)


def test_delay_shifts_entry_exactly():
    px = pd.DataFrame({"A": [100, 110, 121, 133.1, 146.41]}, index=pd.bdate_range("2020-01-01", periods=5))
    tgt = pd.DataFrame({"A": [1.0, np.nan, np.nan, np.nan, np.nan]}, index=px.index)
    r0 = run_backtest(px, tgt, delay=0).returns
    r1 = run_backtest(px, tgt, delay=1).returns
    assert np.allclose(r0.to_numpy(), 0.10)                 # comprado desde el cierre 0
    assert np.allclose(r1.to_numpy(), [0, .1, .1, .1])       # comprado al cierre 1


def test_costs_charged_on_turnover():
    px = gbm(n=10, k=1)
    tgt = buy_and_hold()(px)
    res = run_backtest(px, tgt, cost_bps=10.0, delay=0)
    # el día 0 no tiene retorno y se recorta; el coste de entrada se ve en el día 0
    full = run_backtest(px, tgt, cost_bps=10.0, delay=1)
    assert full.costs.sum() == pytest.approx(10 / 1e4)
    assert full.turnover.sum() == pytest.approx(1.0)
    assert res.costs.sum() == 0  # entrada en el día 0 queda fuera de la serie de retornos


def test_rebalance_costs_scale_with_frequency():
    px = gbm(k=3, sig=0.02)
    m = run_backtest(px, periodic_rebalance(freq="M")(px), cost_bps=5.0)
    d = run_backtest(px, periodic_rebalance(freq="D")(px), cost_bps=5.0)
    # deriva ~ sqrt(t): rebalancear 21x más a menudo cuesta ~sqrt(21)≈4.6x más
    assert d.turnover.sum() > 3 * m.turnover.sum()
    assert d.costs.sum() > m.costs.sum()


def test_cash_earns_rf():
    px = gbm(n=500, k=1)
    tgt = pd.DataFrame(np.nan, index=px.index, columns=px.columns)
    tgt.iloc[0] = 0.0  # todo en caja
    res = run_backtest(px, tgt, rf_annual=0.05)
    years = (px.index[-1] - px.index[0]).days / 365
    assert (1 + res.returns).prod() == pytest.approx(np.exp(0.05 * years), rel=1e-3)


def test_rf_per_period_handles_weekends():
    idx = pd.DatetimeIndex(["2020-01-03", "2020-01-06", "2020-01-07"])  # vie, lun, mar
    rf = rf_per_period(idx, 0.0365)
    assert rf.tolist() == pytest.approx([0.0, 0.0003, 0.0001])


def test_random_signal_has_no_edge():
    px = gbm(n=2500, k=1, mu=0.0, seed=3)
    rng = np.random.default_rng(1)
    sh = []
    for _ in range(100):
        tgt = pd.DataFrame(rng.choice([-1.0, 1.0], size=(len(px), 1)), index=px.index, columns=px.columns)
        sh.append(sharpe(run_backtest(px, tgt).gross))
    assert abs(np.mean(sh)) < 0.15


def test_peeking_signal_is_neutralised_by_delay_but_caught_by_truncation():
    px = gbm(n=1500, k=1, mu=0.0, seed=5)

    def peek(p):  # usa el retorno de mañana: look-ahead
        return np.sign(p.pct_change().shift(-1)).fillna(0.0)

    # sin el motor, con delay=0 parece una máquina de imprimir dinero...
    assert sharpe(run_backtest(px, peek(px), delay=0, cost_bps=0).returns) > 5
    # ...el test de truncamiento la caza
    with pytest.raises(LookAheadError):
        assert_no_lookahead(peek, px)


def test_honest_strategies_pass_truncation():
    px = gbm(n=1500, k=3)
    assert_no_lookahead(buy_and_hold(), px)
    assert_no_lookahead(periodic_rebalance(freq="M"), px)
    assert_no_lookahead(lambda p: np.sign(p.pct_change(20)).fillna(0.0), px)


def test_sum_weights_and_drift():
    px = gbm(n=300, k=2, sig=0.02)
    res = run_backtest(px, buy_and_hold()(px), delay=0)
    w = res.weights
    assert np.allclose(w.sum(axis=1), 1.0)
    assert w.iloc[-1, 0] != pytest.approx(0.5)  # ha derivado
