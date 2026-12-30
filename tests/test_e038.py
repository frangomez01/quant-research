import numpy as np
import pandas as pd
import pytest

from qr.studies.e038_sma200_ucits import (
    FIN_SPREAD,
    backtest,
    fidelity,
    signal_before,
    spy_signal,
)


def test_signal_before_is_strictly_past_and_handles_holidays():
    s = pd.Series([1.0, 0.0, 1.0], index=pd.to_datetime(["2023-01-03", "2023-01-05", "2023-01-06"]))
    d = pd.to_datetime(["2023-01-03", "2023-01-04", "2023-01-05", "2023-01-06", "2023-01-09"])
    out = signal_before(s, d)
    assert np.isnan(out.iloc[0])
    assert out.iloc[1:].tolist() == [1.0, 1.0, 0.0, 1.0]


def test_no_lookahead_in_same_day_close():
    ix = pd.bdate_range("2020-01-01", periods=300)
    rng = np.random.default_rng(0)
    spy = pd.Series(100 * np.cumprod(1 + rng.normal(0, 0.01, 300)), index=ix)
    rf = pd.Series(0.0, index=ix)
    base = backtest(spy, spy_signal(spy), 1.0, 0.0, rf, ix[210])
    spy2 = spy.copy(); spy2.iloc[-1] *= 0.5     # el último cierre no puede cambiar la posición de ese día
    alt = backtest(spy, spy_signal(spy2), 1.0, 0.0, rf, ix[210])
    pd.testing.assert_frame_equal(base.weights, alt.weights)


def test_always_long_2x_pays_financing_spread():
    ix = pd.bdate_range("2020-01-01", periods=60)
    px = pd.Series(100.0, index=ix)
    res = backtest(px, pd.Series(1.0, index=ix), 2.0, 0.0, pd.Series(0.0, index=ix), ix[5])
    days = (ix[-1] - ix[5]).days
    assert res.returns.sum() == pytest.approx(-FIN_SPREAD * days / 365)


def test_weight_one_trades_only_on_changes():
    ix = pd.bdate_range("2020-01-01", periods=20)
    px = pd.Series(np.linspace(100, 120, 20), index=ix)
    sig = pd.Series([1.0] * 8 + [0.0] * 6 + [1.0] * 6, index=ix)
    res = backtest(px, sig, 1.0, 10.0, pd.Series(0.0, index=ix), ix[1])
    # la compra inicial cae en la primera fila, que el motor descarta (no tiene retorno)
    assert int((res.turnover > 0).sum()) == 2


def test_fidelity_thresholds():
    ref = {"cagr": 0.10, "maxdd": -0.30}
    assert fidelity({"cagr": 0.09, "maxdd": -0.33}, {"cagr": 0.08, "maxdd": -0.33}, ref)["pasa"]
    assert not fidelity({"cagr": 0.08, "maxdd": -0.33}, {"cagr": 0.08, "maxdd": -0.33}, ref)["pasa"]
    assert not fidelity({"cagr": 0.09, "maxdd": -0.36}, {"cagr": 0.08, "maxdd": -0.36}, ref)["pasa"]
