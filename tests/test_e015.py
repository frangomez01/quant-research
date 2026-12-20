import numpy as np
import pandas as pd

from qr.studies.e015_us_market_1926 import parse_french_daily, sma_signal, timing_returns, vol_target_signal


def test_parse_french():
    txt = "This file was created\n\n,Mkt-RF,SMB,HML,RF\n19260701,    0.09,   -0.25,   -0.27,    0.01\n19260702,    0.45,   -0.33,   -0.06,    0.01\n\nCopyright 2025\n"
    df = parse_french_daily(txt)
    assert len(df) == 2 and np.isclose(df["mkt_rf"].iloc[1], 0.0045) and df.index[0] == pd.Timestamp("1926-07-01")


def test_timing_uses_next_day():
    ix = pd.bdate_range("2000-01-03", periods=5)
    mkt = pd.Series([0.0, 0.10, -0.10, 0.10, 0.0], index=ix); rf = pd.Series(0.0, index=ix)
    w = pd.Series([1.0, 0.0, 0.0, 1.0, 1.0], index=ix)
    r = timing_returns(mkt, rf, w, cost_bps=0)
    assert np.allclose(r.to_numpy(), [0.10, 0.0, 0.0, 0.0])


def test_signals_causal():
    rng = np.random.default_rng(0)
    ix = pd.bdate_range("2000-01-03", periods=400)
    mkt = pd.Series(rng.normal(0, 0.01, 400), index=ix)
    lvl = (1 + mkt).cumprod()
    for f in (lambda m: sma_signal((1 + m).cumprod()), vol_target_signal):
        full = f(mkt)
        cut = f(mkt.iloc[:300])
        assert np.allclose(full.iloc[:300].dropna(), cut.dropna())
