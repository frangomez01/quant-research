import numpy as np
import pandas as pd
import pytest

from qr.studies import e043_annual_winner as m


@pytest.fixture
def market():
    idx = pd.bdate_range("2000-12-01", "2003-01-31")
    t = np.arange(len(idx))
    px = pd.DataFrame({"UP": 10 * 1.002 ** t, "FLAT": 10.0, "OUT": 10 * 1.004 ** t, "NEW": 10 * 1.01 ** t,
                       "SPY": 100.0}, index=idx)
    px.loc[:"2001-06-29", "NEW"] = np.nan          # sin año completo en 2001
    mem = pd.DataFrame({"symbol": ["UP", "FLAT", "OUT", "NEW"],
                        "opt_in": pd.to_datetime(["1990-01-01"] * 3 + ["2001-07-02"]),
                        "opt_out": pd.to_datetime([None, None, "2001-11-30", None])})
    return px, mem


def test_ranking_uses_only_year_end_members_with_full_year(market):
    px, mem = market
    r = m.ranking(px, mem, 2001)
    assert list(r.index) == ["UP", "FLAT"]          # OUT ya no es miembro; NEW no tiene el año completo


def test_pick_ignores_future_prices(market):
    px, mem = market
    before = m.ranking(px, mem, 2001)
    fut = px.copy()
    fut.loc["2002-01-01":] *= np.linspace(1, 50, (fut.index >= "2002-01-01").sum())[:, None]
    pd.testing.assert_series_equal(before, m.ranking(fut, mem, 2001))


def test_buy_happens_after_the_ranking_window(market):
    px, _ = market
    a, b = m.hold_window(px.index, 2002)
    assert a > m.year_ends(px.index)[2001]
    assert b.year == 2003


def test_compound_costs_and_no_trade_when_repeated():
    v = m.compound([0.0, 0.0], [True, False], 1000, cost=0.01, min_fee=1)
    assert v.iloc[-1] == pytest.approx(1000 * 0.99 * 0.99)
    v = m.compound([0.0], [True], 50, cost=0.001, min_fee=1)
    assert v.iloc[-1] == pytest.approx(48)          # manda el mínimo por orden


def test_tax_scale_and_loss_offset():
    assert m.spanish_tax(10_000) == pytest.approx(6000 * .19 + 4000 * .21)
    # -50 % y luego +100 %: la ganancia queda compensada por la pérdida
    assert m.after_tax([-0.5, 1.0], [True, True], 1e5) == pytest.approx(1e5, rel=0.005)
