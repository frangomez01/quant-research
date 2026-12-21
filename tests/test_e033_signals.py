"""[033] Pivotes, SMT, FVG, IFVG y look-ahead, con casos hechos a mano."""
import numpy as np
import pandas as pd
import pytest

from qr.strategies.ict_smt_ifvg import (
    Params,
    atr,
    bearish_fvgs,
    daily_bias,
    entries,
    find_setups,
    pivot_lows,
    session_of,
    smt_lows,
)

P2 = Params(pivot=2, match=2, smt_window=2, atr=2, fvg_lookback=10, inversion_window=5, order_valid=4)


def frame(ohlc, start="2026-12-01 14:30"):   # 9:30 ET
    idx = pd.date_range(start, periods=len(ohlc), freq="min", tz="UTC")
    return pd.DataFrame(ohlc, columns=["open", "high", "low", "close"], index=idx, dtype=float)


def test_pivote_estricto_y_empate():
    assert pivot_lows(np.array([5, 4, 3, 4, 5.0]), 2).tolist() == [2]
    assert pivot_lows(np.array([5, 3, 3, 4, 5.0]), 2).tolist() == []       # empate
    assert pivot_lows(np.array([5, 4, 3, 4.0]), 2).tolist() == []          # falta la 2ª vela posterior


NQ_LOW = np.array([12, 11, 10, 11, 12, 11, 9, 9.5, 10, 11.0])
ES_LOW = np.array([12, 11, 10, 11, 12, 11, 10.5, 10.5, 11, 11.0])


def test_smt_basica():
    assert smt_lows(NQ_LOW, ES_LOW, P2) == [(2, 6)]


@pytest.mark.parametrize("bar,ok", [(5, False), (6, False), (8, False), (9, True)])
def test_smt_se_anula_si_es_perfora_hasta_el_fin_de_la_ventana(bar, ok):
    es = ES_LOW.copy()
    es[bar] = 9.9
    assert bool(smt_lows(NQ_LOW, es, P2)) is ok


def test_smt_exige_pivote_equivalente_y_ventana_completa():
    assert smt_lows(NQ_LOW, np.linspace(12, 13, 10), P2) == []
    assert smt_lows(NQ_LOW[:8], ES_LOW[:8], P2) == []       # aún no se conoce
    assert smt_lows(NQ_LOW[:9], ES_LOW[:9], P2) == [(2, 6)]


def test_smt_solo_primera_perforacion_y_ultimo_pivote():
    nq = np.r_[NQ_LOW, 8.0, 11, 12, 12]                     # vuelve a perforar el mismo pivote
    es = np.r_[ES_LOW, 11.0, 11, 12, 12]
    assert (2, 10) not in smt_lows(nq, es, P2)


def test_fvg_bajista_y_tamano():
    high = np.array([21, 20, 17, 16.0])
    low = np.array([19, 16.5, 15, 15.0])
    close = np.array([19.5, 16.8, 15.5, 15.5])
    a = atr(high, low, close, 2)
    assert np.isnan(a[0]) and a[2] == pytest.approx((3.5 + 2) / 2)
    assert bearish_fvgs(high, low, close, P2).tolist() == [2, 3]            # huecos 2 y 0,5 (ATR 1,5)
    assert bearish_fvgs(high, low, close, Params(atr=2, fvg_atr=0.5)).tolist() == [2]


#        O     H     L     C
SETUP = [(105, 106, 104, 105),
         (103, 104, 102, 103),
         (101, 102, 100, 101),     # 2: pivote de NQ
         (103, 104, 102, 103),
         (105, 106, 104, 105),     # 4: low 104 = borde del FVG
         (103, 103, 101, 101),
         (101, 101.5, 98, 99),     # 6: FVG (104 > 101,5); perfora el pivote
         (99, 100, 98.5, 99.5),
         (99.5, 101, 99, 100.5),   # 8: SMT conocida
         (100.5, 103, 100, 102.5),
         (102.5, 105, 102, 104.5),  # 10: cierra por encima de 104 -> inversión
         (104.5, 106, 104, 105),   # 11: toca 104, no lo supera
         (105, 105, 103.75, 104.5),  # 12: supera en 1 tick -> entrada
         (104.5, 108, 104, 107)]


def es_of(nq):
    es = nq.copy()
    es.iloc[6:9, 2] = 100.5        # ES aguanta su mínimo de 100
    return es


def test_ifvg_completo():
    nq = frame(SETUP)
    s = find_setups(nq, es_of(nq), P2)
    s = s[s["side"] == 1]
    assert len(s) == 1
    r, t = s.iloc[0], nq.index
    assert (r["t_pivot"], r["t_pierce"], r["t_known"], r["t_extreme"]) == (t[2], t[6], t[8], t[6])
    assert (r["t_fvg"], r["entry"], r["stop"]) == (t[6], 104, 97.75)
    assert (r["t_inversion"], r["t_fill"]) == (t[10], t[12])


def test_corto_es_el_espejo():
    nq = frame(SETUP)
    es = es_of(nq)
    neg = [(-d)[["open", "low", "high", "close"]].set_axis(["open", "high", "low", "close"], axis=1) + 300
           for d in (nq, es)]
    a, b = find_setups(nq, es, P2), find_setups(*neg, P2)
    a, b = a[a["side"] == 1].reset_index(drop=True), b[b["side"] == -1].reset_index(drop=True)
    assert len(a) == len(b) == 1
    for c in ("t_pierce", "t_fvg", "t_inversion", "t_fill"):
        assert a[c].equals(b[c])
    assert b["entry"][0] == 300 - 104 and b["stop"][0] == 300 - 97.75


def test_stop_tocado_antes_de_invertir_anula():
    bars = list(SETUP)
    bars[9] = (100.5, 103, 97.5, 102.5)
    nq = frame(bars)
    es = es_of(nq)
    es.iloc[9, 2] = 101
    s = find_setups(nq, es, P2)
    assert s.loc[s["side"] == 1, "t_inversion"].isna().all()


def test_fvg_invertido_antes_de_la_smt_no_cuenta():
    bars = list(SETUP)
    bars[8] = (99.5, 105, 99, 104.5)
    nq = frame(bars)
    s = find_setups(nq, es_of(nq), P2)
    assert s.loc[s["side"] == 1, "t_fvg"].isna().all()


@pytest.mark.parametrize("start,ok", [("2026-12-01 14:17", False), ("2026-12-01 14:18", True),
                                      ("2026-12-01 16:17", True), ("2026-12-01 16:18", False),
                                      ("2026-07-01 13:18", True)])   # verano: 9:30 ET = 13:30 UTC
def test_franja_de_entrada(start, ok):
    nq = frame(SETUP[:13], start)
    s = find_setups(nq, es_of(nq), P2)
    assert bool(s.loc[s["side"] == 1, "t_fill"].notna().any()) is ok


def test_sesion_globex():
    idx = pd.DatetimeIndex(["2026-12-01 22:59", "2026-12-01 23:00"], tz="UTC")   # 17:59 y 18:00 ET
    assert session_of(idx).strftime("%m-%d").tolist() == ["12-01", "12-02"]


def test_bias_usa_solo_cierres_anteriores():
    d = pd.bdate_range("2026-01-01", periods=30)
    c = pd.Series(np.arange(30.0), index=d)
    ses = d[[10, 19, 20, 25]]
    assert daily_bias(c, ses).tolist() == [0, 0, 1, 1]
    c.iloc[25] = -1e6                        # el cierre del propio día no influye
    assert daily_bias(c, ses).tolist() == [0, 0, 1, 1]


def random_pair(n=3000, seed=3):
    rng = np.random.default_rng(seed)
    common = rng.normal(0, 3, n)
    out = []
    for _ in range(2):
        c = 20000 + np.cumsum(common + rng.normal(0, 1.5, n))
        o = np.r_[20000, c[:-1]]
        h = np.maximum(o, c) + rng.exponential(1, n)
        lo = np.minimum(o, c) - rng.exponential(1, n)
        out.append(pd.DataFrame(np.round(np.c_[o, h, lo, c] * 4) / 4, columns=["open", "high", "low", "close"],
                                index=pd.date_range("2026-12-01 00:00", periods=n, freq="min", tz="UTC")))
    return out


def test_sin_look_ahead_al_truncar():
    nq, es = random_pair()
    full = find_setups(nq, es)
    assert full["t_fill"].notna().sum() >= 1 and full["t_inversion"].notna().sum() >= 10
    rng = np.random.default_rng(0)
    for cut in sorted(rng.integers(100, len(nq) - 1, 60)):
        T = nq.index[cut]
        part = find_setups(nq.iloc[:cut + 1], es.iloc[:cut + 1])
        ref = full[full["t_known"] <= T].reset_index(drop=True)
        for c in ("t_inversion", "t_fill"):
            ref[c] = ref[c].where(ref[c] <= T)
        pd.testing.assert_frame_equal(part, ref, check_dtype=False)


def test_entradas_una_por_sesion_y_con_bias():
    nq, es = random_pair(20000, 5)
    s = find_setups(nq, es)
    libre = entries(s, None)
    assert libre["session"].is_unique and len(libre) >= 3
    largos = entries(s, pd.Series(1, index=pd.DatetimeIndex(s["session"].unique())))
    assert (largos["side"] == 1).all()
