"""[033] Salidas, costes, control aleatorio y veredicto, con casos hechos a mano."""
import numpy as np
import pandas as pd
import pytest

from qr.strategies.ict_smt_ifvg import align, daily_bias, entries, find_setups
from qr.studies.e033_ict import (
    Bars,
    Costs,
    evaluate,
    exit_trade,
    market_entries,
    net_result,
    prepare,
    random_control,
    run_trades,
    variant,
    verdict,
)
from tests.test_e033_signals import random_pair

M = np.arange(570, 580)


def path(*bars):
    return np.array(bars, dtype=float)


def out(x, start=0, side=1, stop=90, target=120):
    return exit_trade(M[: len(x)], x, start, side, stop, target)


def test_objetivo_exige_un_tick_mas():
    assert out(path((100, 105, 99, 104), (104, 120, 103, 119), (119, 119, 110, 111))) == (111, "cierre", 2)
    assert out(path((100, 105, 99, 104), (104, 120.25, 103, 119))) == (120, "objetivo", 1)


def test_misma_vela_cuenta_stop_y_hueco_a_la_apertura():
    assert out(path((100, 101, 99, 100), (100, 125, 90, 110))) == (90, "stop", 1)
    assert out(path((100, 101, 99, 100), (85, 88, 80, 86))) == (85, "stop", 1)


def test_vela_de_entrada_da_stop_pero_no_objetivo():
    assert out(path((100, 130, 99, 100), (100, 101, 99, 100))) == (100, "cierre", 1)
    assert out(path((95, 101, 89, 100), (100, 101, 99, 100))) == (90, "stop", 0)


def test_cota_optimista_invierte_las_ambiguedades():
    both = path((100, 101, 99, 100), (100, 125, 90, 110))
    assert exit_trade(M[:2], both, 0, 1, 90, 120, optimistic=True) == (120, "objetivo", 1)
    first = path((100, 130, 99, 100), (100, 101, 99, 100))
    assert exit_trade(M[:2], first, 0, 1, 90, 120, optimistic=True) == (120, "objetivo", 0)


def test_corto_simetrico():
    x = path((100, 101, 99, 100), (100, 110, 99, 105))
    assert out(x, side=-1, stop=110, target=80) == (110, "stop", 1)
    x = path((100, 101, 99, 100), (99, 100, 79.75, 82))
    assert out(x, side=-1, stop=110, target=80) == (80, "objetivo", 1)


def test_costes_a_mano():
    c = Costs()
    r = net_result(1, 100, 90, 90, "stop", c)               # 10 puntos = 20 $ por contrato
    assert r["contracts"] == 25 and r["R_gross"] == -1
    assert r["pnl"] == pytest.approx(-25 * (20 + 0.5 + 1.248))
    assert r["R_net"] == pytest.approx(-(20 + 0.5 + 1.248) / 20)
    t = net_result(1, 100, 90, 120, "objetivo", c)          # límite: sin slippage
    assert t["R_net"] == pytest.approx((40 - 1.248) / 20)
    x2 = net_result(1, 100, 90, 90, "stop", c.times(2), market_entry=True)
    assert x2["pnl"] == pytest.approx(-25 * (20 + 2 * 1.0 + 2.496))
    assert net_result(1, 1000, 700, 700, "stop", c)["contracts"] == 0


@pytest.fixture(scope="module")
def data():
    nq, es = random_pair(60000, 7)
    daily = nq["close"].resample("1D").last()
    daily.index = daily.index.tz_localize(None)
    warm = pd.Series(np.linspace(19000, 19500, 40), pd.bdate_range("2026-09-01", periods=40))
    return nq, es, pd.concat([warm, daily])


def test_cortar_el_futuro_no_cambia_las_operaciones(data):
    nq, es, daily = data
    d = prepare(nq, es, daily, "dev")
    full = variant(d, use_bias=False)
    assert len(full) >= 8
    cut = d.sessions[len(d.sessions) // 2]
    end = cut.tz_localize("America/New_York") + pd.Timedelta(hours=17)
    a, b = nq[nq.index < end], es[es.index < end]
    part = run_trades(entries(find_setups(a, b), None), Bars(a), 2.0, Costs())
    pd.testing.assert_frame_equal(part, full[full["session"] <= cut].reset_index(drop=True))


def test_dev_y_holdout_no_se_solapan(data):
    d, h = (prepare(*data, p) for p in ("dev", "holdout"))
    assert d.nq.index[-1] < h.nq.index[0] and d.sessions[-1] < h.sessions[0]
    assert len(h.sessions) / (len(h.sessions) + len(d.sessions)) == pytest.approx(0.2, abs=0.02)


def test_entrada_a_mercado_es_la_vela_siguiente(data):
    nq, es, _ = data
    s = find_setups(nq, es)
    a, _ = align(nq, es)
    e = market_entries(s, a, None)
    assert len(e) and (e["t_fill"] - e["t_known"] == pd.Timedelta(minutes=1)).all()
    assert np.allclose(e["entry"], a.loc[e["t_fill"], "open"])


def test_evaluacion_completa_en_ruido(data):
    d = prepare(*data, "dev")
    rep, base = evaluate(d, 100, n_random=20, log=lambda m: None)
    assert len(rep["sensibilidad"]) == 27 and len(rep["ablacion"]) == 4
    assert rep["base"]["n"] == len(base[base["contracts"] > 0])
    assert rep["base"] == rep["sensibilidad"]["pivote 5 · FVG 0.25 · 2.0R"]
    assert rep["base_costes_x2"]["R_neta"] < rep["base"]["R_neta"] < rep["base"]["R_bruta"]
    assert (base["side"].to_numpy() == daily_bias(data[2], base["session"]).to_numpy()).all()


def test_control_ignora_sesiones_sin_velas_en_la_franja():
    def day(d, start):
        i = pd.date_range(f"{d} {start}", f"{d} 15:54", freq="min", tz="America/New_York").tz_convert("UTC")
        return pd.DataFrame(100.0, index=i, columns=["open", "high", "low", "close"])
    bars = Bars(pd.concat([day("2026-12-01", "09:30"), day("2026-12-02", "12:00")]))
    tr = pd.DataFrame({"session": [pd.Timestamp("2026-12-01")], "side": [1], "entry": [100.0], "stop": [90.0],
                       "contracts": [25]})
    r = random_control(tr, bars, None, 2.0, Costs(), n=30)
    assert np.allclose(r, -(0.25 + 0.624) / 10)      # precio plano: solo costes


def test_veredicto():
    def rep(n, lo, hi, m, p95=0.0, y=0.3):
        return {"base": {"n": n, "R_neta": m, "R_neta_ic95": (lo, hi), "mejor_ano_pct": y}, "control": {"p95": p95}}
    good = rep(300, 0.05, 0.3, 0.17)
    assert verdict(good)[0] == "pendiente del holdout"
    assert verdict(good, {"base": {"R_neta": 0.1}})[0] == "validada"
    assert verdict(good, {"base": {"R_neta": -0.1}})[0] == "descartada"
    assert verdict(rep(150, 0.05, 0.3, 0.17))[0] == "no concluyente"
    assert verdict(rep(150, -0.4, -0.1, -0.2))[0] == "descartada"
    assert verdict(rep(300, -0.1, 0.3, 0.1))[0] == "descartada"
    assert verdict(rep(300, 0.05, 0.3, 0.17, p95=0.2))[0] == "descartada"
    assert verdict(rep(300, 0.05, 0.3, 0.17, y=0.6))[0] == "descartada"
