import numpy as np
import pandas as pd
import pytest

from qr.backtest.checks import assert_no_lookahead
from qr.backtest.engine import run_backtest
from qr.data.calendar import month_position, sessions
from qr.strategies.published import dual_momentum, rsi, rsi_bollinger, turn_of_month, xs_momentum


def walk(cols, start="2015-01-01", end="2020-12-31", seed=0):
    ix = sessions()
    ix = ix[(ix >= start) & (ix <= end)]
    rng = np.random.default_rng(seed)
    return pd.DataFrame(100 * np.exp(np.cumsum(rng.normal(0, 0.012, (len(ix), len(cols))), axis=0)), ix, cols)


def rf(px):
    return pd.Series(0.02, index=px.index)


@pytest.mark.parametrize("make,cols", [
    (lambda px: turn_of_month(), ["SPY"]),
    (lambda px: dual_momentum(rf(px)), ["SPY", "EFA", "IEF"]),
    (lambda px: xs_momentum(), list("ABCDE")),
    (lambda px: rsi_bollinger(), ["SPY", "QQQ"]),
])
def test_causal(make, cols):
    px = walk(cols)
    assert_no_lookahead(make(px), px, n_cuts=30)


def test_turn_of_month_earns_exactly_the_window():
    px = walk(["SPY"])
    res = run_backtest(px, turn_of_month()(px))
    held = res.weights["SPY"].shift(1).fillna(0) > 0.5   # peso al cierre previo = retorno ganado hoy
    pos = month_position(res.returns.index)
    want = (pos["left"] == 0) | (pos["day"] <= 3)
    assert (held[5:] == want[5:]).all()


def test_calendar_known_dates():
    s = sessions()
    for d in ("2021-07-05", "2022-06-20", "2023-04-07", "2021-12-24", "2023-01-02"):
        assert pd.Timestamp(d) not in s
    for d in ("2021-12-31", "2021-06-18", "1997-01-20"):
        assert pd.Timestamp(d) in s


def test_dual_momentum_choices():
    ix = sessions()[:600]
    t = np.arange(600)
    up, flat, down = 100 * 1.001 ** t, 100 * 1.0002 ** t, 100 * 0.999 ** t
    r = pd.Series(0.02, index=ix)
    last = lambda a, b: dual_momentum(r)(pd.DataFrame({"SPY": a, "EFA": b, "IEF": flat}, ix)).dropna().iloc[-1].idxmax()
    assert last(up, down) == "SPY"
    assert last(down, up) == "EFA"
    assert last(down, down) == "IEF"


def test_xs_momentum_picks_winners_and_sums_to_one():
    ix = sessions()[:400]
    px = pd.DataFrame({c: 100 * (1 + g) ** np.arange(400) for c, g in zip("ABCDE", (0, 1e-4, 2e-4, 3e-4, 4e-4), strict=True)}, ix)
    w = xs_momentum(top=3)(px).dropna().iloc[-1]
    assert list(w[w > 0].index) == ["C", "D", "E"] and w.sum() == pytest.approx(1)


def test_rsi_bollinger_enters_after_crash_and_exits_above_mean():
    ix = sessions()[:120]
    p = np.r_[np.full(60, 100.0) + np.tile([0.1, -0.1], 30), np.linspace(97, 85, 10), np.linspace(86, 110, 50)]
    px = pd.DataFrame({"X": p}, ix)
    pos = rsi_bollinger()(px).ffill()["X"]
    assert pos.iloc[59] == 0 and pos.iloc[69] == 1 and pos.iloc[-1] == 0
    assert rsi(px)["X"].dropna().between(0, 100).all()


def test_shifted_null_separates_signal_from_luck():
    from qr.studies.e009_etf_batch import shifted_null
    px = walk(["A"], seed=3)
    up = (px.pct_change().shift(-2) > 0).astype(float)      # mira el futuro a propósito
    assert shifted_null(run_backtest(px, up), px, n=200) < 0.02
    rnd = pd.DataFrame(np.random.default_rng(1).integers(0, 2, px.shape).astype(float), px.index, px.columns)
    assert shifted_null(run_backtest(px, rnd), px, n=200) > 0.02
