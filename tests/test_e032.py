import numpy as np
import pandas as pd

from qr.positioning import form4
from qr.studies import e032_insider_purchases as e


def _tx(owner, dates, code="P", filed_lag=2, issuer=1, rel="Director"):
    d = pd.to_datetime(dates)
    return pd.DataFrame({"accession": [f"a{owner}{i}" for i in range(len(d))], "filing_date": d + pd.Timedelta(days=filed_lag),
                         "trans_date": d, "issuer_cik": issuer, "ticker": "ABC", "owner_cik": owner,
                         "relationship": rel, "security": "Common", "code": code, "shares": 1000.0,
                         "price": 20.0, "ad": "A" if code == "P" else "D"})


def test_classification_routine_vs_opportunistic():
    routine = _tx(1, ["2010-03-10", "2011-03-11", "2012-03-09", "2013-07-01"])
    opp = _tx(2, ["2010-03-10", "2011-05-11", "2012-08-09", "2013-07-01"])
    nohist = _tx(3, ["2012-03-10", "2013-07-01"])
    cls = form4.classify_insiders(pd.concat([routine, opp, nohist]))
    c13 = cls[cls["year"] == 2013].set_index("owner_cik")
    assert c13.loc[1, "routine"] and not c13.loc[2, "routine"]
    assert 3 not in c13.index


def test_classification_is_causal():
    # una operación de diciembre de 2012 presentada en 2013 no cuenta para 2013
    t = _tx(1, ["2010-12-28", "2011-12-28", "2012-12-28"], filed_lag=5)
    cls = form4.classify_insiders(t)
    assert cls[(cls["year"] == 2013) & (cls["owner_cik"] == 1)].empty


def test_events_exclude_ten_percent_owner_and_sales():
    t = pd.concat([_tx(1, ["2013-07-01"], rel="TenPercentOwner"), _tx(2, ["2013-07-01"], code="S")])
    assert form4.build_events(t).empty
    ev = form4.build_events(_tx(4, ["2013-07-01"], rel="Officer"))
    assert len(ev) == 1 and ev["filing_date"].iat[0] == pd.Timestamp("2013-07-03")


def _px(n=60, splits=None):
    idx = pd.bdate_range("2020-01-01", periods=n)
    c = pd.Series(np.linspace(10, 20, n), idx)
    df = pd.DataFrame({"Open": c * 0.99, "High": c * 1.01, "Low": c * 0.98, "Close": c, "Adj Close": c})
    return e.make_px(df, splits)


def test_entry_is_after_filing_date():
    px = _px()
    fd = px.close.index[10]
    days, g, n, info = e.event_path(px, fd)
    assert days[0] == px.close.index[11] and len(days) == e.HOLD
    assert np.isclose(g[0], px.close.iloc[11] / px.open.iloc[11] - 1)
    assert n[0] < g[0] and n[-1] < g[-1] and np.allclose(n[1:-1], g[1:-1])


def test_half_spread_is_causal():
    px = _px()
    h, l, c = px.high.copy(), px.low.copy(), px.close.copy()
    hs1 = e.abdi_ranaldo_half_spread(h, l, c)
    h.iloc[40:] *= 1.2
    hs2 = e.abdi_ranaldo_half_spread(h, l, c)
    pd.testing.assert_series_equal(hs1.iloc[:40], hs2.iloc[:40])


def test_unadjust_split():
    idx = pd.bdate_range("2020-01-01", periods=4)
    c = pd.Series([5.0, 5.0, 5.0, 5.0], idx)
    raw = e.unadjusted_close(c, pd.Series([2.0], [idx[2]]))
    assert list(raw) == [10.0, 10.0, 5.0, 5.0]


def test_calendar_portfolio_equal_weight():
    idx = pd.bdate_range("2020-01-01", periods=5)
    p = e.calendar_portfolio([(idx[:2], np.array([0.1, 0.1])), (idx[1:3], np.array([0.3, 0.3]))], idx)
    assert np.allclose(p["ret"], [0.1, 0.2, 0.3, 0, 0]) and list(p["n"]) == [1, 2, 1, 0, 0]


def test_newey_west_matches_iid_without_lags():
    x = pd.Series(np.random.default_rng(0).normal(0.1, 1, 5000))
    mu, t = e.newey_west_t(x, lags=0)
    assert abs(t - mu / x.std(ddof=0) * np.sqrt(len(x))) < 1e-9
