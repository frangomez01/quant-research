import numpy as np
import pandas as pd
import pytest

from qr.paper.report import (
    backtest_signal,
    model_return,
    monthly,
    slippage,
    to_markdown,
)


def _prices(n=320, seed=0):
    idx = pd.bdate_range("2026-01-01", periods=n)
    p = pd.Series(100 * np.exp(np.cumsum(np.random.default_rng(seed).normal(0.0005, 0.01, n))), index=idx)
    return p


def test_backtest_signal_matches_live_rule():
    signal_from_closes = pytest.importorskip("qr.paper.sma200").signal_from_closes
    p = _prices()
    for d in p.index[250:260]:
        live, _, _ = signal_from_closes(p, d)
        assert backtest_signal(p, pd.DatetimeIndex([d])).iloc[0] == live


def test_slippage_sign():
    f = pd.DataFrame({"side": ["BOT", "SLD"], "shares": [10, 10], "price": [101.0, 99.0],
                      "commission": [1.0, 1.0], "date": pd.to_datetime(["2026-03-02", "2026-03-03"])})
    close = pd.Series([100.0, 100.0], index=pd.to_datetime(["2026-03-02", "2026-03-03"]))
    s = slippage(f, close)
    assert np.allclose(s["slip_bps"], [100.0, 100.0])  # ambas peor que el cierre


def test_model_return_unlevered_equals_price_return():
    p = _prices(50)
    r = model_return(p, pd.Series(0.0, index=p.index), pd.Series(1.0, index=p.index))
    assert np.allclose(r.dropna(), p.pct_change().dropna())


def test_monthly_end_to_end():
    p = _prices()
    month = str(p.index[-1].to_period("M"))
    days = p.index[p.index.to_period("M") == pd.Period(month)]
    sig = backtest_signal(p, days).astype(int)
    j = pd.DataFrame({"date": days, "signal": sig.to_numpy(), "netliq": 1e6 * (1 + np.arange(len(days)) * 1e-3)})
    j.loc[0, "signal"] = 1 - j.loc[0, "signal"]
    r = monthly(j, pd.DataFrame(columns=["side", "shares", "price", "commission", "date"]), p, p,
                pd.Series(0.04, index=p.index), month)
    assert r["senal"]["difieren"] == [str(days[0].date())]
    assert "seguimiento" in r and "Paper SMA200" in to_markdown(r)
