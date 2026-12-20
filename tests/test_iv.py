"""Tests de qr.options.iv y qr.options.chains ([025])."""
import numpy as np
import pandas as pd
import pytest

from qr.options.chains import (
    butterfly_arbitrage,
    calendar_arbitrage,
    quality_filter,
    year_fraction,
)
from qr.options.iv import iv_american, iv_deamericanized, iv_european, no_arb_bounds
from qr.options.pricing import bs_price, fd_price
from qr.studies.e025_iv_surface import model_free_variance, roundtrip_check

S, R, Q = 100.0, 0.04, 0.01


def test_roundtrip_grid():
    rt = roundtrip_check()
    assert rt["err_sigma_vega>=0.01"] < 1e-9
    assert rt["err_reprecio"] < 1e-10


@pytest.mark.parametrize("kind", ["call", "put"])
def test_roundtrip_extremes(kind):
    # vols muy bajas y muy altas, plazos de 1 día a 3 años
    for sig in (0.02, 0.1, 0.5, 1.5, 3.0):
        for T in (1 / 365, 0.25, 3.0):
            for K in (70.0, 100.0, 130.0):
                p = bs_price(S, K, T, R, sig, Q, kind)
                lo, hi = no_arb_bounds(S, K, T, R, Q, kind)
                iv = iv_european(p, S, K, T, R, Q, kind)
                if np.isfinite(iv):
                    # error en precio al repreciar, no en σ (mal condicionado con vega ≈ 0)
                    assert bs_price(S, K, T, R, iv, Q, kind) == pytest.approx(p, abs=1e-10)
                    assert p - lo >= 1e-6
                else:
                    assert p - lo < 1e-6 or p >= hi


def test_outside_bounds_is_nan():
    lo, hi = no_arb_bounds(S, 90.0, 0.5, R, Q, "call")
    assert np.isnan(iv_european(lo - 0.01, S, 90.0, 0.5, R, Q, "call"))
    assert np.isnan(iv_european(hi + 0.01, S, 90.0, 0.5, R, Q, "call"))
    assert np.isnan(iv_european(0.0, S, 120.0, 0.5, R, Q, "call"))  # bid 0
    assert np.isnan(iv_european(np.nan, S, 120.0, 0.5, R, Q, "call"))


def test_vectorised_mixed_kinds():
    K = np.array([90.0, 100.0, 110.0, 120.0])
    kinds = np.array(["put", "put", "call", "call"])
    sig = np.array([0.3, 0.25, 0.2, 0.18])
    p = np.where(kinds == "call", bs_price(S, K, 0.5, R, sig, Q, "call"), bs_price(S, K, 0.5, R, sig, Q, "put"))
    assert iv_european(p, S, K, 0.5, R, Q, kinds) == pytest.approx(sig, abs=1e-9)


def test_american_iv_roundtrip():
    sig = 0.27
    p = fd_price(S, 105.0, 1.0, 0.06, sig, 0.0, "put", american=True, n_x=200, n_t=100, rannacher=2).price
    assert iv_american(p, S, 105.0, 1.0, 0.06, 0.0, "put") == pytest.approx(sig, abs=1e-5)
    # tratarla como europea sobreestima la vol (la EEP se atribuye a vol)
    assert iv_european(p, S, 105.0, 1.0, 0.06, 0.0, "put") > sig + 0.01


def test_deamericanized_close_to_exact():
    sig = 0.22
    for K in (85.0, 95.0):  # puts OTM
        p = fd_price(S, K, 0.5, 0.05, sig, 0.01, "put", american=True, n_x=400, n_t=200, rannacher=2).price
        iv, eep = iv_deamericanized(p, S, K, 0.5, 0.05, 0.01, "put")
        assert eep > 0
        assert float(iv) == pytest.approx(sig, abs=2e-3)


def test_model_free_variance_flat_vol():
    sig, T = 0.2, 30 / 365
    K = np.arange(50.0, 160.5, 0.5)
    F = S * np.exp((R - Q) * T)
    rows = [
        {"strike": k, "right": "P" if k < F else "C", "T": T, "spot": S,
         "px": bs_price(S, k, T, R, sig, Q, "put" if k < F else "call")}
        for k in K
    ]
    var = model_free_variance(pd.DataFrame(rows), R, Q, "px")
    assert np.sqrt(var) == pytest.approx(sig, abs=2e-3)


def _chain(prices: dict[float, tuple[float, float]], exp="2027-01-15") -> pd.DataFrame:
    return pd.DataFrame(
        [{"expiration": pd.Timestamp(exp), "right": "C", "strike": k, "bid": b, "ask": a} for k, (b, a) in prices.items()]
    )


def test_butterfly_exec_vs_center():
    # convexa con bid/ask amplios: el centro viola (0,5·(9+1) - 5,5 < 0) pero no es ejecutable
    ch = _chain({90: (8.5, 9.5), 100: (5.0, 6.0), 110: (0.5, 1.5)})
    bf = butterfly_arbitrage(ch, 0.04)
    assert not bf["arb_exec"].iloc[0]
    assert bf["arb_center"].iloc[0]
    ch2 = _chain({90: (8.9, 9.0), 100: (5.5, 5.6), 110: (0.9, 1.0)})
    assert butterfly_arbitrage(ch2, 0.04)["arb_exec"].iloc[0]


def test_calendar_arbitrage_detects_inversion():
    k = np.linspace(-0.1, 0.1, 5)
    a = pd.DataFrame({"expiration": pd.Timestamp("2027-01-15"), "T": 0.1, "k": k, "iv_bid": 0.40, "iv_ask": 0.41,
                      "iv_center": 0.405})
    b = pd.DataFrame({"expiration": pd.Timestamp("2027-02-19"), "T": 0.2, "k": k, "iv_bid": 0.20, "iv_ask": 0.21,
                      "iv_center": 0.205})
    cal = calendar_arbitrage(pd.concat([a, b]), k_grid=np.array([0.0]))
    assert cal["arb_exec"].all()  # 0,40²·0,1 > 0,21²·0,2


def test_quality_filter_and_year_fraction():
    ts = pd.Timestamp("2026-12-18 21:00", tz="UTC")
    exp = pd.Series(pd.to_datetime(["2026-12-21", "2027-12-17"]))
    T = year_fraction(ts, exp)
    assert T.iloc[0] == pytest.approx(3 / 365)
    assert T.iloc[1] == pytest.approx(364 / 365)
    df = pd.DataFrame({"bid": [0.0, 1.0, 2.0, 1.0], "ask": [0.1, 0.9, 2.2, 1.2], "T": [0.1, 0.1, 0.1, 1 / 365]})
    assert len(quality_filter(df)) == 1  # bid 0, cruzada y plazo < 2 días fuera


def test_implied_forward_recovers_carry():
    from qr.options.chains import implied_forward

    S0, r, q_true, T, sig = 100.0, 0.04, 0.02, 0.5, 0.2
    rows = []
    for k in np.arange(96.0, 104.5, 1.0):
        c = bs_price(S0, k, T, r, sig, q_true, "call")
        p = fd_price(S0, k, T, r, sig, q_true, "put", american=True, n_x=400, n_t=200, rannacher=2).price
        for right, px in (("C", c), ("P", p)):
            rows.append({"strike": k, "right": right, "bid": px - 0.01, "ask": px + 0.01, "T": T, "spot": S0})
    f = implied_forward(pd.DataFrame(rows), r, q0=0.0)
    assert f["F"] == pytest.approx(S0 * np.exp((r - q_true) * T), abs=0.01)
    assert f["q"] == pytest.approx(q_true, abs=5e-4)
