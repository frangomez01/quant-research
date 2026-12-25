"""Tests de [026]: realizada, sin look-ahead, HAC y Clark-West."""
import numpy as np
import pandas as pd
import pytest

from qr.studies.e026_vrp import (
    H_RV,
    build,
    clark_west,
    month_end,
    ols_hac,
    oos_forecast,
    short_variance,
)


def _fake(n=3000, seed=0):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("1990-01-01", periods=n)
    r = 0.01 * rng.standard_normal(n)
    return pd.DataFrame({"spx": 100 * np.exp(np.cumsum(r)), "vix": 20.0, "rf": 0.0}, index=idx), r


def test_realized_vol_is_forward_and_past():
    df, r = _fake()
    b = build(df)
    t = 100
    fut = r[t + 1 : t + 1 + H_RV]
    past = r[t - H_RV + 1 : t + 1]
    assert b["rv_fut"].iloc[t] == pytest.approx(np.sqrt(252 / H_RV * np.sum(fut**2)))
    assert b["rv_past"].iloc[t] == pytest.approx(np.sqrt(252 / H_RV * np.sum(past**2)))
    assert b["xret_21"].iloc[t] == pytest.approx(np.sum(fut))
    # con σ diaria 1% la realizada ≈ 15,9%
    assert b["rv_fut"].mean() == pytest.approx(0.01 * np.sqrt(252), rel=0.05)


def test_short_variance_zero_when_implied_equals_realized():
    m = pd.DataFrame({"vix": [0.2, 0.2], "rv_fut": [0.2, 0.4]})
    sv = short_variance(m)
    assert sv.iloc[0] == pytest.approx(0.0)
    assert sv.iloc[1] == pytest.approx((0.04 - 0.16) / 0.08)


def test_oos_forecast_has_no_lookahead():
    df, _ = _fake(6000)
    m = month_end(build(df))
    m["xret_63"] = np.arange(len(m), dtype=float)  # objetivo = número de fila
    fc = oos_forecast(m, "xret_63", 3, oos_start="1995-01-01", min_obs=12)
    d = m[["vrp_exante", "xret_63"]].dropna()
    for t, row in fc.iterrows():
        i = d.index.get_loc(t)
        # la media expansiva solo ve objetivos de filas ≤ i-4: max = i-4, media = (i-4)/2
        assert row["f_mean"] == pytest.approx((i - 3 - 1) / 2)


def test_ols_hac_and_clark_west_detect_signal():
    rng = np.random.default_rng(1)
    x = rng.standard_normal(600)
    y = 0.5 * x + rng.standard_normal(600)
    beta, t, _r2 = ols_hac(y, x, lags=3)
    assert beta == pytest.approx(0.5, abs=0.1)
    assert t > 5
    idx = pd.date_range("1990-01-31", periods=600, freq="ME")
    m = pd.DataFrame({"vrp_exante": x, "y": y}, index=idx)
    fc = oos_forecast(m, "y", 1, oos_start="2000-01-01")
    r2_os, _cw_t, p = clark_west(fc, lags=1)
    assert r2_os > 0.1 and p < 0.01
    m["y"] = rng.standard_normal(600)  # sin señal
    r2_os0, _, p0 = clark_west(oos_forecast(m, "y", 1, oos_start="2000-01-01"), lags=1)
    assert r2_os0 < 0.02 and p0 > 0.01
