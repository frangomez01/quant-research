"""[019] Motor por operaciones, IBS y momentum absoluto sobre datos sintéticos."""
import numpy as np
import pandas as pd
import pytest

from qr.replication.data import bars_from_long, splice
from qr.replication.report import period_report, reproduces, verdict
from qr.replication.trades import (TRADE_COLUMNS, exposure_matched, trade_returns, trade_stats,
                                   trades_to_daily, year_stats)
from qr.strategies.abs_momentum import abs_momentum_trades, month_end_signal
from qr.strategies.ibs import ibs, ibs_trades


def bars(close, open_=None, high=None, low=None, start="2020-01-01"):
    c = np.asarray(close, float)
    o = c if open_ is None else np.asarray(open_, float)
    h = np.maximum(c, o) if high is None else np.asarray(high, float)
    lo = np.minimum(c, o) if low is None else np.asarray(low, float)
    idx = pd.bdate_range(start, periods=len(c))
    return pd.DataFrame({"open": o, "high": h, "low": lo, "close": c,
                         "aopen": o, "ahigh": h, "alow": lo, "aclose": c}, index=idx)


def T(rows):
    return pd.DataFrame(rows, columns=TRADE_COLUMNS)


# ---------------------------------------------------------------- motor
def test_daily_returns_compound_to_trade_return():
    b = bars([100, 101, 99, 103, 104])
    d = b.index
    tr = T([(d[1], 101.0, d[3], 103.0, 1, True)])
    out = trades_to_daily(tr, b["aclose"])
    assert (1 + out["ret"]).prod() - 1 == pytest.approx(103 / 101 - 1)
    assert out.loc[d[1], "ret"] == 0 and not out.loc[d[1], "held"]
    assert out["held"].sum() == 2


def test_intraday_entry_and_same_day_exit():
    b = bars([100, 100, 100])
    d = b.index
    out = trades_to_daily(T([(d[1], 98.0, d[1], 100.0, 1, False)]), b["aclose"])
    assert out.loc[d[1], "ret"] == pytest.approx(100 / 98 - 1)
    assert out.loc[d[1], "held"]


def test_short_side_and_costs():
    b = bars([100, 100, 90])
    d = b.index
    tr = T([(d[0], 100.0, d[2], 90.0, -1, True)])
    out = trades_to_daily(tr, b["aclose"], cost_bps=10)
    assert out.loc[d[2], "gross"] == pytest.approx(0.10)
    assert out["cost"].sum() == pytest.approx(0.001)   # el coste de entrada cae en d[0], que se recorta
    assert trade_returns(tr, 10).iloc[0] == pytest.approx(0.10 - 0.002)


def test_rf_only_when_flat_and_financing_when_overnight():
    b = bars([100, 100, 100, 100])
    d = b.index
    rf = pd.Series(0.001, index=d)
    out = trades_to_daily(T([(d[1], 100.0, d[2], 100.0, 1, True)]), b["aclose"], rf_daily=rf,
                          financing_annual=0.365)
    assert out.loc[d[1], "ret"] == pytest.approx(0.001)      # noche d0→d1 sin posición
    assert out.loc[d[2], "ret"] == pytest.approx(-0.001)     # noche d1→d2 con posición: sin rf, paga 1 día
    assert out.loc[d[3], "ret"] == pytest.approx(0.001)


def test_overlap_and_out_of_calendar_rejected():
    b = bars([100] * 5)
    d = b.index
    with pytest.raises(ValueError):
        trades_to_daily(T([(d[0], 1.0, d[3], 1.0, 1, True), (d[2], 1.0, d[4], 1.0, 1, True)]), b["aclose"])
    with pytest.raises(ValueError):
        trades_to_daily(T([(pd.Timestamp("1999-01-01"), 1.0, d[1], 1.0, 1, True)]), b["aclose"])


def test_trade_stats_win_rate_pf_and_concentration():
    d = pd.bdate_range("2020-01-01", periods=20)
    rows = [(d[2 * i], 100.0, d[2 * i + 1], p, 1, True) for i, p in enumerate([110, 105, 95, 90, 102, 101])]
    s = trade_stats(T(rows))
    assert s["n_trades"] == 6 and s["win_rate"] == pytest.approx(4 / 6)
    assert s["profit_factor"] == pytest.approx((0.10 + 0.05 + 0.02 + 0.01) / 0.15)
    assert s["top5_share_of_profit"] == pytest.approx((0.10 + 0.05 + 0.02 + 0.01 - 0.05) / 0.03)


def test_year_stats_and_exposure_matched():
    idx = pd.bdate_range("2020-12-30", periods=4)
    r = pd.Series([0.1, 0.0, -0.05, 0.0], index=idx)
    y = year_stats(r)
    assert y["years"] == 2 and y["profitable_years"] == 1
    m = exposure_matched(pd.Series([0.1, -0.1], index=idx[:2]), 0.25, pd.Series(0.01, index=idx[:2]))
    assert m.tolist() == pytest.approx([0.0325, -0.0175])


# ---------------------------------------------------------------- IBS
def test_ibs_value_and_flat_bar():
    b = bars([10, 15], high=[20, 15], low=[10, 15])
    v = ibs(b)
    assert v.iloc[0] == 0.0 and np.isnan(v.iloc[1])


def test_ibs_entry_exit_rules():
    # IBS por día: 0.1 (entra), 0.1 (sigue), 0.6 (sale), 0.4, 0.15 (entra), 0.55 (sale)
    lo, hi = np.full(6, 90.0), np.full(6, 110.0)
    ib = np.array([0.1, 0.1, 0.6, 0.4, 0.15, 0.55])
    c = lo + ib * (hi - lo)
    tr = ibs_trades(bars(c, high=hi, low=lo))
    d = pd.bdate_range("2020-01-01", periods=6)
    assert list(tr["entry_date"]) == [d[0], d[4]] and list(tr["exit_date"]) == [d[2], d[5]]
    assert tr["entry_at_close"].all()


def test_ibs_exit_not_checked_on_entry_day_and_next_open_has_no_lookahead():
    lo, hi = np.full(4, 90.0), np.full(4, 110.0)
    c = lo + np.array([0.1, 0.9, 0.3, 0.3]) * 20
    o = np.array([100.0, 101.0, 102.0, 103.0])
    b = bars(c, open_=o, high=hi, low=lo)
    t1 = ibs_trades(b)
    assert t1["exit_date"].iloc[0] == b.index[1]
    t2 = ibs_trades(b, execution="next_open")
    assert t2["entry_date"].iloc[0] == b.index[1] and t2["entry_px"].iloc[0] == 101.0
    assert t2["exit_date"].iloc[0] == b.index[2] and t2["exit_px"].iloc[0] == 102.0
    assert not t2["entry_at_close"].any()


def test_ibs_changing_future_does_not_change_past_trades():
    rng = np.random.default_rng(0)
    c = 100 * np.cumprod(1 + rng.normal(0, 0.01, 300))
    b = bars(c, high=c * 1.01, low=c * (0.985 + 0.01 * rng.random(300)))
    t_full = ibs_trades(b)
    b2 = b.copy(); b2.iloc[200:] *= 1.3
    t_cut = ibs_trades(b2)
    done = t_full[t_full["exit_date"] < b.index[200]]
    pd.testing.assert_frame_equal(done.reset_index(drop=True), t_cut.iloc[:len(done)].reset_index(drop=True))


# ---------------------------------------------------------------- momentum
def _monthly_bars():
    idx = pd.bdate_range("2019-01-01", "2021-06-30")
    m = np.arange(len(idx))
    c = np.where(idx < "2020-03-01", 100 + 0.1 * m, 100 + 0.1 * m - 60.0)   # caída fuerte en marzo de 2020
    o = c - 0.05
    return pd.DataFrame({"open": o, "high": c, "low": o, "close": c, "aopen": o, "ahigh": c,
                         "alow": o, "aclose": c}, index=idx)


def test_month_end_signal_uses_12_months_back():
    b = _monthly_bars()
    s = month_end_signal(b["close"], 12)
    assert s.index[0] == pd.Timestamp("2020-01-31")   # el primer fin de mes con 12 meses de historia
    assert s.loc["2020-02-28"].item() and not s.loc["2020-03-31"].item()


def test_abs_momentum_executes_next_open_and_merges():
    b = _monthly_bars()
    tr = abs_momentum_trades(b, lookback=12)
    first = tr.iloc[0]
    assert first["entry_date"] == pd.Timestamp("2020-02-03")
    assert first["entry_px"] == b.loc["2020-02-03", "aopen"]
    assert first["exit_date"] == pd.Timestamp("2020-04-01")      # señal off el 31-mar, sale en la apertura siguiente
    pm = abs_momentum_trades(b, lookback=12, per_month=True)
    assert len(pm) > len(tr)
    # casi la misma P&L sin costes: el día de cambio de mes suma (no compone) el tramo de cierre y el de reapertura.
    # Por eso la P&L se calcula siempre con las operaciones unidas y la versión mensual solo da estadísticas.
    r1 = (1 + trades_to_daily(tr, b["aclose"])["ret"]).prod()
    r2 = (1 + trades_to_daily(pm, b["aclose"])["ret"]).prod()
    assert r1 == pytest.approx(r2, rel=1e-3)


# ---------------------------------------------------------------- datos e informe
def test_bars_from_long_adjusts_and_splices():
    long = pd.DataFrame({"date": pd.bdate_range("2020-01-01", periods=3), "ticker": "X",
                         "open": [10, 11, 12.0], "high": [11, 12, 13.0], "low": [9, 10, 11.0],
                         "close": [10, 11, 12.0], "adj_close": [5, 5.5, 6.0], "volume": 1})
    b = bars_from_long(long, "X")
    assert b["aopen"].tolist() == pytest.approx([5, 5.5, 6])
    early = b.copy(); early[["aopen", "ahigh", "alow", "aclose"]] *= 10
    late = b.iloc[1:]
    s = splice(early, late)
    assert s["aclose"].tolist() == pytest.approx([5, 5.5, 6])


def test_period_report_and_verdict_shape():
    rng = np.random.default_rng(1)
    c = 100 * np.cumprod(1 + rng.normal(0.0003, 0.01, 800))
    b = bars(c, high=c * (1 + 0.01 * rng.random(800)), low=c * (1 - 0.01 * rng.random(800)), start="2014-01-01")
    tr = ibs_trades(b)
    rf = pd.Series(0.0, index=b.index)
    r = period_report(tr, b, rf, 3.0, None, "2015-12-31", n_trials=39, n_boot=50)
    assert 0 < r["strategy"]["exposure"] < 1
    assert r["buy_hold_same_exposure"]["sharpe"] == pytest.approx(r["buy_hold"]["sharpe"], rel=1e-6)
    v, why = verdict(r, r, r, 1.1, 0.8)
    assert v in {"descartar", "seguir investigando", "candidata a paper trading"} and why
    assert reproduces({"win_rate": 0.62, "profit_factor": 1.4}, {"win_rate": 0.60, "profit_factor": 1.5})


# ---------------------------------------------------------------- Turnaround Tuesday
from qr.strategies.turnaround_tuesday import turnaround_tuesday_trades  # noqa: E402


def _week_bars(mon_open, mon_low, closes_before=100.0, n=3):
    # 2 semanas: lunes 2024-01-01 ... ; las n sesiones previas al lunes de la 2.ª semana fijan la media
    idx = pd.bdate_range("2024-01-01", periods=10)
    c = np.full(10, closes_before)
    o, lo = c.copy(), c.copy() - 1
    o[5], lo[5] = mon_open, mon_low      # idx[5] = lunes 2024-01-08
    c[5], c[6] = 99.0, 101.0
    return pd.DataFrame({"open": o, "high": np.maximum(o, c) + 1, "low": lo, "close": c,
                         "aopen": o, "ahigh": np.maximum(o, c) + 1, "alow": lo, "aclose": c}, index=idx)


def test_tt_gap_below_enters_at_open_and_exits_tuesday_close():
    b = _week_bars(mon_open=98.0, mon_low=97.0)
    tr = turnaround_tuesday_trades(b, n=3)
    t = tr.iloc[-1]
    assert t["entry_date"] == pd.Timestamp("2024-01-08") and t["entry_px"] == 98.0
    assert t["exit_date"] == pd.Timestamp("2024-01-09") and t["exit_px"] == 101.0


def test_tt_cross_enters_at_sma_and_no_cross_no_trade():
    b = _week_bars(mon_open=100.5, mon_low=99.5)
    t = turnaround_tuesday_trades(b, n=3).iloc[-1]
    assert t["entry_px"] == pytest.approx(100.0)          # media de los 3 cierres previos
    b2 = _week_bars(mon_open=100.5, mon_low=100.2)
    tr2 = turnaround_tuesday_trades(b2, n=3)
    assert pd.Timestamp("2024-01-08") not in set(tr2["entry_date"])


def test_tt_sma_excludes_monday_close():
    b = _week_bars(mon_open=100.5, mon_low=99.5)
    b.loc["2024-01-08", ["close", "aclose"]] = 50.0         # un cierre del lunes muy bajo no puede cambiar la media
    t = turnaround_tuesday_trades(b, n=3).iloc[-1]
    assert t["entry_px"] == pytest.approx(100.0)


def test_tt_tuesday_holiday_exits_next_session():
    b = _week_bars(mon_open=98.0, mon_low=97.0).drop(pd.Timestamp("2024-01-09"))
    t = turnaround_tuesday_trades(b, n=3).iloc[-1]
    assert t["exit_date"] == pd.Timestamp("2024-01-10")


# ---------------------------------------------------------------- deriva nocturna [031]
from qr.strategies.overnight import night_day_split, overnight_trades  # noqa: E402


def test_overnight_returns_are_close_to_next_open():
    b = bars([100, 102, 101], open_=[99, 101, 103])
    tr = overnight_trades(b)
    d = trades_to_daily(tr, b["aclose"])
    assert d["ret"].tolist() == pytest.approx([101 / 100 - 1, 103 / 102 - 1])
    s = night_day_split(b)
    bh = b["aclose"].pct_change().dropna()
    assert ((1 + s["night"]) * (1 + s["day"]) - 1).tolist() == pytest.approx(bh.tolist())


# ---------------------------------------------------------------- ruptura del rango [019c]
from qr.strategies.range_breakout import range_breakout_trades, server_time  # noqa: E402


def _fx_day(path_mid, spread=0.02, day="2024-01-10"):
    """Barras horarias desde las 00:00 servidor (17:00 NY del día anterior, invierno = 22:00 UTC)."""
    t0 = pd.Timestamp(day) - pd.Timedelta(hours=2)      # 00:00 servidor = 22:00 UTC del día anterior (invierno)
    idx = pd.date_range(t0, periods=len(path_mid), freq="h", tz="UTC")
    o, h, lo, c = (np.array([p[k] for p in path_mid], float) for k in range(4))
    bid = pd.DataFrame({"open": o, "high": h, "low": lo, "close": c}, index=idx)
    return bid, bid + spread


def test_server_time_is_ny_plus_7():
    t = pd.DatetimeIndex([pd.Timestamp("2024-01-09 22:00", tz="UTC"), pd.Timestamp("2024-07-09 21:00", tz="UTC")])
    assert list(server_time(t).hour) == [0, 0]


def test_breakout_long_then_close_at_21():
    flat = [(100, 100.5, 99.5, 100)] * 6                 # rango 99.5-100.5
    sess = [(100, 100.2, 99.8, 100)] * 2 + [(100.2, 101, 100.1, 100.9)] + [(100.9, 101.2, 100.8, 101)] * 12
    bid, ask = _fx_day(flat + sess + [(101.1, 101.2, 101, 101.1)] * 3)
    tr = range_breakout_trades(bid, ask)
    t = tr.iloc[0]
    assert t["side"] == 1 and t["entry_px"] == pytest.approx(100.5)     # el ask toca 100.5 dentro de la barra
    assert t["exit_px"] == pytest.approx(101.1)                          # bid de apertura de la barra de las 21:00


def test_breakout_short_stopped_and_worst_case_same_bar():
    flat = [(100, 100.5, 99.5, 100)] * 6
    sess = [(99.6, 99.7, 99.3, 99.4), (99.4, 100.6, 99.3, 100.5)] + [(100.5, 100.6, 100.4, 100.5)] * 13
    bid, ask = _fx_day(flat + sess + [(100.5, 100.6, 100.4, 100.5)] * 3)
    t = range_breakout_trades(bid, ask, slip=0.01).iloc[0]
    assert t["side"] == -1 and t["entry_px"] == pytest.approx(99.49)
    assert t["exit_px"] == pytest.approx(100.51)                          # stop en el máximo + deslizamiento
    # entrada y stop en la misma barra → stop
    sess2 = [(100, 100.9, 99.2, 100)] + [(100, 100.1, 99.9, 100)] * 14
    bid2, ask2 = _fx_day(flat + sess2 + [(100, 100.1, 99.9, 100)] * 3)
    t2 = range_breakout_trades(bid2, ask2).iloc[0]
    assert t2["side"] * (t2["exit_px"] / t2["entry_px"] - 1) < 0


def test_no_breakout_no_trade():
    flat = [(100, 100.5, 99.5, 100)] * 6
    bid, ask = _fx_day(flat + [(100, 100.2, 99.8, 100)] * 18, spread=0.0)
    assert range_breakout_trades(bid, ask).empty


# ---------------------------------------------------------------- momentum intradía [030]
from qr.strategies.intraday_momentum import intraday_momentum_trades, session_table  # noqa: E402


def _bars30(days_closes):
    """days_closes: lista de listas de 13 cierres (9:30 ... 15:30); apertura = cierre anterior."""
    rows = []
    for d, closes in days_closes:
        start = pd.Timestamp(f"{d} 09:30", tz="America/New_York")
        prev = closes[0]
        for k, c in enumerate(closes):
            rows.append((start + pd.Timedelta(minutes=30 * k), prev, max(prev, c), min(prev, c), c))
            prev = c
    idx = pd.DatetimeIndex([r[0] for r in rows]).tz_convert("UTC")
    return pd.DataFrame([r[1:] for r in rows], index=idx, columns=["open", "high", "low", "close"])


def test_intraday_momentum_signal_and_prices():
    d1 = [100.0] * 13
    d2 = [101.0] + [101.5] * 11 + [102.0]            # r1 = 101/100 - 1 > 0; última media hora 101.5 → 102
    d3 = [99.0] + [99.0] * 11 + [98.0]               # r1 = 99/102 - 1 < 0; corto
    b = _bars30([("2024-01-08", d1), ("2024-01-09", d2), ("2024-01-10", d3)])
    t = session_table(b)
    assert t.loc["2024-01-09", "r1"] == pytest.approx(0.01)
    tr = intraday_momentum_trades(b)
    assert list(tr["side"]) == [1, -1]
    assert tr.iloc[0]["entry_px"] == 101.5 and tr.iloc[0]["exit_px"] == 102.0
    assert tr.iloc[1]["entry_px"] == 99.0 and tr.iloc[1]["exit_px"] == 98.0
    assert list(intraday_momentum_trades(b, long_only=True)["side"]) == [1]


def test_intraday_momentum_skips_short_sessions():
    b = _bars30([("2024-01-08", [100.0] * 13), ("2024-01-09", [101.0] * 7)])   # sin barra de las 15:30
    assert intraday_momentum_trades(b).empty
