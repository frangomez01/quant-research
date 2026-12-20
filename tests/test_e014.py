import numpy as np
import pandas as pd

from qr.backtest.checks import assert_no_lookahead
from qr.studies.e014_aggressive import (
    cagr_rows,
    lever,
    max_dd,
    monthly_blend,
    solve_L,
    tsmom_ls,
)


def test_lever_one_is_identity():
    r = np.array([0.01, -0.02, 0.005]); rf = np.full(3, 1e-4); sp = np.full(3, 5e-5)
    assert np.allclose(lever(r, rf, 1.0, sp), r)


def test_solve_L_matches_target_dd():
    rng = np.random.default_rng(1)
    r = rng.normal(3e-4, 0.006, 2000); rf = np.zeros(2000); sp = np.zeros(2000)
    target = np.array([max_dd(r)[0] * 2])
    L = solve_L(r, rf, sp, target)[0]
    assert 1.5 < L < 3.0
    assert abs(max_dd(lever(r, rf, L, sp))[0] - target[0]) < 1e-3


def test_solve_L_caps():
    r = np.full(500, 1e-4)
    assert solve_L(r, np.zeros(500), np.zeros(500), np.array([-0.5]))[0] == 3.0


def test_cagr_rows():
    assert np.isclose(cagr_rows(np.full(252, 0.001))[0], 1.001 ** 252 - 1)


def test_monthly_blend_constant():
    ix = pd.bdate_range("2020-01-01", periods=60)
    df = pd.DataFrame({"a": 0.01, "b": 0.0}, index=ix)
    out = monthly_blend(df, {"a": 0.5, "b": 0.5})
    assert np.isclose(out.iloc[0], 0.005)


def test_tsmom_ls_no_lookahead():
    rng = np.random.default_rng(0)
    ix = pd.bdate_range("2010-01-01", periods=600)
    px = pd.DataFrame(np.exp(np.cumsum(rng.normal(0, 0.01, (600, 3)), axis=0)), index=ix, columns=list("abc"))
    w = tsmom_ls()(px)
    assert (w.dropna(how="all").abs().sum(axis=1) <= 3.0 + 1e-9).all()
    assert (w.dropna(how="all") < 0).any().any()
    assert_no_lookahead(tsmom_ls(), px)
