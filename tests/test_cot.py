import numpy as np
import pandas as pd

from qr.backtest.checks import assert_no_lookahead
from qr.positioning.cot import available_from, combine, features
from qr.strategies.regime import regime_selector
from qr.studies.e013_cot import episodes, forward_excess, holm, shift_test
from tests.test_published import walk


def avail(d):
    return available_from(pd.DatetimeIndex([d]))[0]


def test_publication_dates():
    assert avail("2022-03-08") == pd.Timestamp("2022-03-11")      # martes -> viernes
    assert avail("2022-11-22") == pd.Timestamp("2022-11-28")      # Acción de Gracias -> lunes
    assert avail("2019-01-08") == pd.Timestamp("2019-03-08")      # cierre del gobierno
    assert avail("2013-10-01") == pd.Timestamp("2013-11-08")
    assert avail("1998-03-10") == pd.Timestamp("1998-03-20")      # publicación no semanal


def raw(n=400, seed=0, start="2010-01-05"):
    ix = pd.date_range(start, periods=n, freq="7D")
    x = np.random.default_rng(seed).integers(100, 1000, (n, 4)).astype(float)
    return pd.DataFrame(x, ix, ["nc_long", "nc_short", "c_long", "c_short"]).assign(oi=5000.0)


def test_features_are_causal_and_need_three_years():
    r = raw()
    full = features(r)
    cut = features(r.iloc[:300])
    pd.testing.assert_frame_equal(full.loc[:cut.index[-1]], cut)
    first = full["nc_pct"].dropna()
    assert first.index[0] >= r.index[0] + pd.Timedelta("1095D")
    assert first.between(0, 1).all()


def test_late_report_never_overrides_newer_one():
    f = features(raw(start="2016-01-05", n=410))
    assert f.index.is_monotonic_increasing and f.index.is_unique
    assert f["report_date"].is_monotonic_increasing
    assert (f.index > pd.DatetimeIndex(f["report_date"])).all()


def test_combine_weights_small_contract():
    a, b = raw(5), raw(5, seed=1)
    m = combine({"big": a, "mini": b}, {"big": 1.0, "mini": 0.2})
    assert np.allclose(m["nc_long"], a["nc_long"] + b["nc_long"] / 5)


def test_forward_return_starts_after_signal():
    ix = pd.bdate_range("2020-01-01", periods=40)
    p = pd.Series(np.arange(100.0, 140.0), ix)
    f = forward_excess(p, pd.Series(0.0, ix), ix[[3, 30]], 4)
    assert f.iloc[0] == p.iloc[24] / p.iloc[4] - 1 and np.isnan(f.iloc[1])


def test_shift_test_detects_signal_and_not_noise():
    rng = np.random.default_rng(0)
    pct = rng.random(800)
    noise = rng.normal(0, 0.02, 800)
    assert shift_test(pct, noise + 0.03 * (pct - 0.5))[1] < 0.01
    ps = [shift_test(rng.random(300), rng.normal(0, 1, 300))[1] for _ in range(60)]
    assert 0.3 < np.mean(ps) < 0.7


def test_holm_and_episodes():
    assert np.allclose(holm(pd.Series([0.01, 0.04, 0.03])), [0.03, 0.06, 0.06])
    assert episodes(pd.Series([1, 1, 0, 1] + [0] * 10 + [1], dtype=bool)) == 2


def test_selector_is_causal_and_crowding_only_removes_longs():
    px = walk(["A", "B"])
    ohlc = {"high": px * 1.01, "low": px * 0.99, "close": px}
    crowd = pd.DataFrame({"A": [True], "B": [False]}, index=[px.index[500]])
    plain, cot = regime_selector(ohlc), regime_selector(ohlc, crowded=crowd)
    assert_no_lookahead(plain, px, n_cuts=20)
    assert_no_lookahead(cot, px, n_cuts=20)
    w0, w1 = plain(px).ffill(), cot(px).ffill()
    assert (w1["A"].iloc[501:] == 0).all() and w0["A"].iloc[501:].gt(0).any()
    pd.testing.assert_series_equal(w0["B"], w1["B"])
    pd.testing.assert_frame_equal(w0.iloc[:499], w1.iloc[:499])
