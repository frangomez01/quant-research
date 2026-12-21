"""Tests de [034]: causalidad, exposición, walk-forward y corte del holdout."""
import numpy as np
import pandas as pd
import pytest

from qr.data.coinmetrics import parse_btc
from qr.strategies.price_vs_sma import price_above_sma, sma_ensemble
from qr.studies.e034_btc_trend import walk_forward, yearly_folds


def _px(n=2200, seed=0):
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2010-07-18", periods=n)
    return pd.DataFrame({"BTC-USD": 100 * np.exp(np.cumsum(0.001 + 0.03 * rng.standard_normal(n)))}, index=idx)


def test_ensemble_is_causal_and_bounded():
    px = _px()
    full = sma_ensemble()(px)
    for cut in (300, 777, 1500):
        pd.testing.assert_frame_equal(full.iloc[:cut], sma_ensemble()(px.iloc[:cut]))
    held = full.ffill().dropna()["BTC-USD"]
    assert held.index[0] == px.index[199]
    assert np.allclose((held * 5).round(), held * 5) and held.between(0, 1).all()


def test_ensemble_is_mean_of_single_filters():
    px = _px(seed=1)
    singles = sum(price_above_sma(n)(px).ffill() for n in (10, 20, 50, 100, 200)) / 5
    pd.testing.assert_frame_equal(sma_ensemble()(px).ffill().iloc[199:], singles.iloc[199:])


def test_yearly_folds_do_not_overlap():
    px = _px()
    folds = yearly_folds(px.index, 2014, 2015, "2011-03-01")
    for f in folds:
        assert f.train_end + pd.Timedelta(days=1) == f.test_start
        assert f.train_start == pd.Timestamp("2011-03-01")
    assert folds[1].test_start == pd.Timestamp("2015-01-01")


def test_walk_forward_choice_ignores_future():
    px = _px(seed=2)
    a = walk_forward(px, 25.0, None)
    fut = px.copy()
    fut.loc["2015-01-01":] = fut.loc["2015-01-01":] * np.linspace(1, 9, len(fut.loc["2015-01-01":]))[:, None]
    b = walk_forward(fut, 25.0, None)
    assert a.folds["params"].iloc[:2].tolist() == b.folds["params"].iloc[:2].tolist()
    pd.testing.assert_series_equal(a.oos.returns.loc[:"2014-12-31"], b.oos.returns.loc[:"2014-12-31"])


def test_parse_drops_holdout_and_rejects_gaps():
    rows = [f"{d.date()},{i + 1}" for i, d in enumerate(pd.date_range("2023-12-28", "2024-01-05"))]
    s = parse_btc("time,PriceUSD\n" + "\n".join(rows))
    assert s.index[-1] == pd.Timestamp("2023-12-31")
    with pytest.raises(ValueError):
        parse_btc("time,PriceUSD\n" + "\n".join(rows[:1] + rows[2:]))
