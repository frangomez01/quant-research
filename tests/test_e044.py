import numpy as np
import pandas as pd
import pytest

from qr.data.binance import check_bars
from qr.studies.e044_btc_4h_breakout import first_breaks, simulate


def make(close, start="2020-01-01"):
    c = np.asarray(close, float)
    o = np.r_[c[0], c[:-1]]
    ix = pd.date_range(start, periods=len(c), freq="15min")
    return pd.DataFrame({"open": o, "high": np.maximum(o, c), "low": np.minimum(o, c), "close": c, "volume": 1.0}, ix)


def walk(n=4000, seed=1):
    return make(100 * np.exp(np.cumsum(np.random.default_rng(seed).normal(0, 0.003, n))))


def test_entry_exit_by_hand():
    c = np.full(64, 100.0)
    c[18:] = 101.0      # la vela 18 cierra por encima del rango [100, 100]
    c[34:] = 103.0
    t = simulate(make(c)).iloc[0]
    assert t["entry"] == pd.Timestamp("2020-01-01 04:45")     # apertura de la vela 19
    assert t["exit"] == pd.Timestamp("2020-01-01 08:45")
    assert t["gross"] == pytest.approx(103 / 101 - 1)


def test_incomplete_range_gives_no_signal():
    c = np.full(32, 100.0)
    c[18:] = 101.0
    b = make(c)
    assert len(first_breaks(b)) == 1
    assert len(first_breaks(b.drop(b.index[3]))) == 0


def test_no_overlap_and_no_lookahead():
    b = walk()
    full = simulate(b)
    assert (full["entry"].to_numpy()[1:] >= full["exit"].to_numpy()[:-1]).all()
    for cut in range(200, 4000, 97):
        part = simulate(b.iloc[:cut])
        pd.testing.assert_frame_equal(part, full[full["exit"] <= b.index[cut - 1]])


def test_short_mirrors_long():
    b = walk()
    inv = pd.DataFrame({"open": 1 / b["open"], "high": 1 / b["low"], "low": 1 / b["high"], "close": 1 / b["close"]})
    assert list(simulate(b, -1)["entry"]) == list(simulate(inv, 1)["entry"])


def test_holdout_is_rejected():
    with pytest.raises(ValueError, match="holdout"):
        check_bars(make([100.0] * 10, "2023-12-31 23:00"))
