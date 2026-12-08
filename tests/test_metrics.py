import numpy as np
import pandas as pd
import pytest

from qr.backtest.benchmarks import buy_and_hold_table, equal_weight_returns
from qr.backtest.metrics import cagr, drawdown, max_drawdown_duration, sharpe


def s(vals):
    return pd.Series(vals, index=pd.bdate_range("2020-01-01", periods=len(vals)), dtype=float)


def test_cagr_constant_return():
    r = s([0.001] * 252)
    assert cagr(r) == pytest.approx(1.001 ** 252 - 1)


def test_sharpe_known_value():
    r = s([0.01, -0.01] * 126 + [0.0])
    r = r - r.mean() + 0.001  # media 0.001
    assert sharpe(r) == pytest.approx(np.sqrt(252) * 0.001 / r.std(ddof=1))


def test_sharpe_random_walk_near_zero():
    rng = np.random.default_rng(1)
    vals = [sharpe(s(rng.normal(0, 0.01, 252 * 10))) for _ in range(200)]
    # error estándar del Sharpe anual con 10 años ≈ 1/sqrt(10) ≈ 0.32
    assert abs(np.mean(vals)) < 0.1
    assert 0.2 < np.std(vals) < 0.45


def test_drawdown_and_duration():
    r = s([0.1, -0.5, 0.0, 0.2, 1.0])  # 1.1 -> 0.55 -> 0.55 -> 0.66 -> 1.32
    assert drawdown(r).min() == pytest.approx(-0.5)
    assert max_drawdown_duration(r) == 3


def test_equal_weight_matches_manual_without_drift():
    # dos activos con el mismo retorno: la cartera EW tiene ese retorno
    px = pd.DataFrame({"A": 100 * 1.01 ** np.arange(60), "B": 50 * 1.01 ** np.arange(60)},
                      index=pd.bdate_range("2020-01-01", periods=60))
    ew = equal_weight_returns(px)
    assert np.allclose(ew.to_numpy(), 0.01)


def test_buy_and_hold_table_shape():
    px = pd.DataFrame({"A": 100 * 1.001 ** np.arange(300), "B": 100 * 1.0005 ** np.arange(300)},
                      index=pd.bdate_range("2020-01-01", periods=300))
    t = buy_and_hold_table(px)
    assert list(t.index) == ["A", "B", "EW_monthly"]
    assert t.loc["A", "max_dd"] == 0
