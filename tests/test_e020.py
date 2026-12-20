import numpy as np
import pandas as pd

from qr.studies.e020_industry_momentum import _first_monthly_block, momentum_weights


def test_parse_first_block():
    txt = ("header\n  Average Value Weighted Returns -- Monthly\n,A,B\n192607,   1.00,  -2.00\n192608,   0.50,   0.10\n\n"
           "  Average Equal Weighted Returns -- Monthly\n,A,B\n192607,   9,   9\n")
    df = _first_monthly_block(txt)
    assert len(df) == 2 and np.isclose(df.loc[pd.Period("1926-07", "M"), "B"], -0.02)


def test_momentum_skips_last_month_and_is_causal():
    ix = pd.period_range("2000-01", periods=30, freq="M")
    rng = np.random.default_rng(0)
    r = pd.DataFrame(rng.normal(0.01, 0.05, (30, 5)), index=ix, columns=list("abcde"))
    w = momentum_weights(r, top=2)
    r2 = r.copy(); r2.iloc[20:] = 0.5  # cambiar el futuro y el mes t-1 no altera el peso de t=21
    w2 = momentum_weights(r2, top=2)
    assert w.iloc[:21].equals(w2.iloc[:21])
    assert np.allclose(w.dropna().sum(axis=1), 1.0)
