import numpy as np
import pandas as pd
import pytest

from qr.backtest.checks import assert_no_lookahead
from qr.strategies.risk_premia import (
    CARRY,
    DEFENSIVE,
    SLEEVES,
    TREND,
    carry_weights,
    defensive_weights,
    risk_premia_portfolio,
    trend_weights,
)
from qr.studies import e036_risk_premia as e36

COLS = [*sorted({*TREND, *CARRY, *DEFENSIVE}), "PUT"]


@pytest.fixture(scope="module")
def data():
    rng = np.random.default_rng(3)
    idx = pd.bdate_range("2007-01-01", periods=900)
    mkt = rng.normal(3e-4, 0.01, len(idx))
    r = pd.DataFrame({c: 0.5 * mkt + rng.normal(1e-4, 0.006, len(idx)) for c in COLS}, index=idx)
    r["SPY"] = mkt
    px = 100 * (1 + r).cumprod()
    carry = pd.DataFrame(rng.normal(0.01, 0.02, (len(idx), len(CARRY))), index=idx, columns=list(CARRY))
    return px, carry, pd.Series(0.02, index=idx)


def test_sin_lookahead(data):
    px, carry, _ = data
    assert_no_lookahead(risk_premia_portfolio(carry), px, n_cuts=4)


def test_topes_de_bruto_y_put(data):
    px, carry, _ = data
    for sl in (SLEEVES, ["puts"], ["defensiva"]):
        w = risk_premia_portfolio(carry, sl, target_vol=1.0)(px).dropna(how="all")
        assert len(w) > 20
        assert w.abs().sum(axis=1).max() <= 2 + 1e-9
        assert w["PUT"].max() <= 0.5 + 1e-12


def test_llega_al_objetivo_de_vol_si_no_hay_tope(data):
    px, carry, _ = data
    w = risk_premia_portfolio(carry, target_vol=0.01)(px).dropna(how="all")
    cov = px.pct_change().loc[: w.index[-1]].iloc[-60:].cov() * 252
    x = w.iloc[-1]
    assert np.sqrt(x @ cov @ x) == pytest.approx(0.01)


def test_tendencia_signo_y_bruto(data):
    px, _, _ = data
    w = trend_weights(px, px.pct_change())
    mom = px.iloc[-1] / px.iloc[-253] - 1
    assert (np.sign(w) == np.sign(mom[list(TREND)])).all()
    assert w.abs().sum() == pytest.approx(1)


def test_carry_deja_en_caja_lo_no_positivo_y_excluye_sin_historia(data):
    px, _, _ = data
    r = px.pct_change()
    c = pd.Series(-0.01, index=list(CARRY))
    c["HYG"], c["TLT"] = 0.05, 0.03
    w = carry_weights(px, r, c)
    assert set(w[w > 0].index) == {"HYG", "TLT"} and len(w) == 4 and w.sum() < 1
    px2 = px.copy()
    px2.loc[px2.index[:-100], "HYG"] = np.nan
    assert "HYG" not in carry_weights(px2, px2.pct_change(fill_method=None), c).index


def test_defensiva_neutral_a_mercado(data):
    px, _, _ = data
    r = px.pct_change().iloc[-252:]
    w = defensive_weights(r)
    p = r[w.index] @ w
    assert p.cov(r["SPY"]) == pytest.approx(0, abs=1e-12)


def test_senal_de_carry():
    idx = pd.bdate_range("2010-01-01", periods=300)
    close = pd.DataFrame({"A": 100.0}, index=idx)
    div = pd.DataFrame({"A": 0.0}, index=idx)
    div.iloc[::21] = 0.5
    c = e36.carry_signal(close, div, pd.Series(0.02, index=idx))["A"]
    assert c.iloc[:251].isna().all()
    assert c.iloc[-1] == pytest.approx(12 * 0.5 / 100 - 0.02)


def test_put_paga_el_roll_mensual():
    idx = pd.bdate_range("2010-01-01", "2010-12-31")
    lvl = e36.put_net_level(pd.Series(100.0, index=idx))
    assert lvl.iloc[-1] == pytest.approx(100 * (1 - e36.PUT_ROLL_COST) ** 12)


def test_estres_cuesta_mas_y_no_paga_interes_a_cortos(data):
    px, _, rf = data
    p = px[["SPY"]]
    tg = pd.DataFrame(np.nan, index=p.index, columns=p.columns)
    tg.iloc[0] = -0.5
    a, b = e36.backtest(p, tg, rf), e36.backtest(p, tg, rf, stress=True)
    d = (a.returns - b.returns).iloc[5:]
    expected = (-a.weights["SPY"].shift(1) * a.rf).iloc[5:]
    assert np.allclose(d, expected)


def test_spy_constante_iguala_la_vol(data):
    px, _, rf = data
    res, k = e36.constant_spy(px, rf, px.index[10], 0.004)
    assert res.returns.std() == pytest.approx(0.004, rel=1e-4) and 0 < k < 1


def test_nula_de_desplazamiento_rechaza_nan(data):
    from qr.validation.nulls import shifted_null

    px, _, rf = data
    p = px[["SPY", "HYG"]].copy()
    tg = pd.DataFrame(0.5, index=p.index, columns=p.columns)
    res = e36.backtest(p, tg, rf)
    assert 0 < shifted_null(res, p, n=50) <= 1
    p.iloc[:100, 1] = np.nan
    with pytest.raises(ValueError):
        shifted_null(res, p, n=50)
