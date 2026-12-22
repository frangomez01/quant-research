import numpy as np
import pandas as pd
import pytest

from qr.backtest.engine import run_backtest
from qr.backtest.open_exec import run_backtest_open, simulate_open
from qr.strategies.ibs_trend import ibs_trend_spans, spans_to_targets
from qr.strategies.vol_target import vol_target_targets
from qr.studies.e037_ibs_trend_voltarget import monthly_mix
from qr.validation.nulls import random_entry_targets


def make_bars(n=900, seed=0, drift=0.0008):
    rng = np.random.default_rng(seed)
    ix = pd.bdate_range("2000-01-03", periods=n)
    c = 100 * np.exp(np.cumsum(rng.normal(drift, 0.01, n)))
    o = np.r_[100, c[:-1]] * np.exp(rng.normal(0, 0.004, n))
    h = np.maximum(o, c) * (1 + rng.uniform(0, 0.006, n))
    lo = np.minimum(o, c) * (1 - rng.uniform(0, 0.006, n))
    return pd.DataFrame({"open": o, "high": h, "low": lo, "close": c}, index=ix)


def signals(bars):
    ix = bars["SPY"].index
    a = spans_to_targets(ibs_trend_spans(bars), ix, list(bars))
    b = vol_target_targets(bars["SPY"]["close"].rename("SPY"))
    return a, b


@pytest.mark.parametrize("cut", [250, 431, 700, 898])
def test_modificar_el_futuro_no_cambia_senales_ni_retornos_pasados(cut):
    bars = {"SPY": make_bars(seed=1), "QQQ": make_bars(seed=2)}
    fut = {k: b.copy() for k, b in bars.items()}
    rng = np.random.default_rng(cut)
    for b in fut.values():
        b.iloc[cut + 1:] *= rng.uniform(0.3, 3.0, size=(len(b) - cut - 1, 1))
    s0, s1 = signals(bars), signals(fut)
    assert s0[0].notna().any(axis=None)
    for x, y in zip(s0, s1):
        pd.testing.assert_frame_equal(x.iloc[:cut + 1], y.iloc[:cut + 1])

    def rets(b, t):
        f = {k: pd.DataFrame({a: b[a][k] for a in t.columns}) for k in ("open", "close")}
        return run_backtest_open(f["open"], f["close"], t, 2.0, 0.03).returns

    for x, y in zip(s0, s1):
        pd.testing.assert_series_equal(rets(bars, x).iloc[:cut], rets(fut, y).iloc[:cut])


def test_el_test_de_lookahead_detecta_una_senal_tramposa():
    b = make_bars()
    f = b.copy()
    f.iloc[501:] *= 2
    cheat = lambda z: vol_target_targets(z["close"].shift(-1).rename("SPY"))
    assert not cheat(b).iloc[:501].equals(cheat(f).iloc[:501])


def test_motor_a_la_apertura_coincide_con_el_motor_al_cierre_si_no_hay_hueco():
    """Si la apertura de t+1 es el cierre de t, ejecutar en ella equivale a delay=0 en engine.py."""
    b = make_bars()
    close = b[["close"]].set_axis(["SPY"], axis=1)
    t = vol_target_targets(close["SPY"])
    new = run_backtest_open(close.shift(1).fillna(close.iloc[0]), close, t, 0.0, 0.03)
    old = run_backtest(close, t, 0.0, 0.03, delay=0)
    # con rf difieren en el interés de la noche de la operación: aquí se cobra con el peso antiguo
    np.testing.assert_allclose(new.returns, old.returns, atol=1e-4)
    assert abs((1 + new.returns).prod() / (1 + old.returns).prod() - 1) < 1e-3
    zero = run_backtest_open(close.shift(1).fillna(close.iloc[0]), close, t, 0.0, 0.0)
    np.testing.assert_allclose(zero.returns, run_backtest(close, t, 0.0, 0.0, delay=0).returns, atol=1e-12)


def test_cuenta_a_mano_de_una_operacion():
    ix = pd.bdate_range("2020-01-01", periods=4)
    o = pd.DataFrame({"A": [100, 102, 106, 110.0]}, index=ix)
    c = pd.DataFrame({"A": [100, 105, 108, 99.0]}, index=ix)
    t = pd.DataFrame({"A": [0.5, np.nan, 0.0, np.nan]}, index=ix)
    r = run_backtest_open(o, c, t, 10.0).returns
    k = 1 - 0.5 * 10 / 1e4
    assert r.iloc[0] == pytest.approx(k * (1 + 0.5 * (105 / 102 - 1)) - 1)
    # capital final = liquidez 0,5 + 0,5 invertido de 102 a 110, menos costes de entrada y salida
    gross = 0.5 + 0.5 * 110 / 102
    w_exit = 0.5 * 110 / 102 / gross
    assert (1 + r).prod() == pytest.approx(gross * k * (1 - w_exit * 10 / 1e4))


def test_exposicion_nunca_pasa_del_100_y_no_toca_el_otro_activo():
    ix = pd.bdate_range("2020-01-01", periods=5)
    p = pd.DataFrame({"A": [100, 100, 150, 150, 150.0], "B": [50.0] * 5}, index=ix)
    t = pd.DataFrame({"A": [0.5, np.nan, np.nan, np.nan, np.nan], "B": [np.nan, np.nan, 0.5, np.nan, np.nan]}, index=ix)
    r = run_backtest_open(p, p, t)
    assert r.weights["A"].iloc[-1] == pytest.approx(0.6)
    assert r.weights["B"].iloc[-1] == pytest.approx(0.4)
    assert r.weights.sum(axis=1).max() <= 1 + 1e-12


def _flat_uptrend(n=230):
    ix = pd.bdate_range("2020-01-01", periods=n)
    c = np.linspace(100, 150, n)
    return pd.DataFrame({"open": c, "high": c + 1, "low": c - 1, "close": c}, index=ix)  # IBS = 0,5


def test_reglas_de_entrada_salida_y_limite_de_sesiones():
    b = _flat_uptrend()
    b.iloc[210, b.columns.get_loc("low")] = b["close"].iloc[210]  # IBS = 0
    s = ibs_trend_spans({"A": b}).iloc[0]
    assert (s.signal, s.entry, s.exit_signal, s.exit, s.reason) == (210, 211, 215, 216, "sesiones")
    b.iloc[212, b.columns.get_loc("high")] = b["close"].iloc[212]  # IBS = 1
    s = ibs_trend_spans({"A": b}).iloc[0]
    assert (s.exit_signal, s.exit, s.reason) == (212, 213, "ibs")


def test_ibs_justo_en_el_umbral_no_da_senal_aunque_el_ajuste_meta_ruido():
    b = _flat_uptrend()
    c = b["close"].iloc[210]
    b.iloc[210] = [c, c + 0.8, c - 0.2, c]  # IBS = 0,20 exacto: la regla es "< 0,20"
    for f in (1.0, 0.5556, 0.7896, 0.8567, 0.33333):
        assert ibs_trend_spans({"A": b * f}).empty


def test_sin_senal_si_maximo_igual_a_minimo_o_bajo_la_sma200():
    b = _flat_uptrend()
    b.iloc[210] = b["close"].iloc[210]  # H = L
    assert ibs_trend_spans({"A": b}).empty
    d = _flat_uptrend().iloc[::-1].set_axis(b.index)  # tendencia bajista
    d.iloc[210, d.columns.get_loc("low")] = d["close"].iloc[210]
    assert ibs_trend_spans({"A": d}).empty


def test_vol_target_banda_y_tope():
    c = make_bars()["close"].rename("SPY")
    t = vol_target_targets(c, 0.12, 20)["SPY"].dropna()
    assert (t <= 1).all() and (t > 0).all()
    assert (t.diff().dropna().abs() > 0.10).all()


def test_control_aleatorio_conserva_operaciones_duraciones_y_filtro():
    ok = np.zeros(600, dtype=bool)
    ok[100:400] = True
    dur = np.array([1, 2, 2, 5, 5, 5, 3])
    tg = random_entry_targets(ok, dur, 50, 0.5, np.random.default_rng(0))
    for row in tg:
        e, x = np.flatnonzero(row == 0.5), np.flatnonzero(row == 0.0)
        assert sorted(x - e) == sorted(dur)
        assert ok[e].all() and (e[1:] > x[:-1]).all()


def test_senda_unica_igual_que_en_lote():
    b = make_bars()
    p, o = b[["close"]].to_numpy(), b[["open"]].to_numpy()
    t = vol_target_targets(b["close"]).to_numpy()
    empty = np.full_like(t, np.nan)
    r = simulate_open(o, p, np.stack([t, empty]), np.array([2.0]), np.zeros(len(p)))
    one = simulate_open(o, p, t[None], np.array([2.0]), np.zeros(len(p)))
    np.testing.assert_allclose(r["net"][0], one["net"][0])
    assert (r["net"][1] == 0).all()


def test_cartera_mensual_80_20():
    b = make_bars()
    c = b[["close"]].set_axis(["SPY"], axis=1)
    o = b[["open"]].set_axis(["SPY"], axis=1)
    hold = pd.DataFrame(np.nan, index=c.index, columns=["SPY"])
    hold.iloc[0] = 1.0
    x = run_backtest_open(o, c, hold)
    cash = run_backtest_open(o, c, hold * np.nan)
    np.testing.assert_allclose(monthly_mix(x, x, 0.0).returns, x.returns, atol=1e-12)
    assert monthly_mix(cash, x, 0.0).returns.iloc[0] == pytest.approx(0.8 * x.returns.iloc[0])
