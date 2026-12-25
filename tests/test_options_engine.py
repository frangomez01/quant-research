"""Motor de opciones con una cadena sintética de Black-Scholes: fechas, precios, comisiones y casos raros."""
import numpy as np
import pandas as pd
import pytest

from qr.backtest.options_engine import (
    Costs,
    Leg,
    LockedSample,
    Market,
    Rules,
    monthly_schedule,
    open_sample,
    payoff_extremes,
    run_options,
)
from qr.options.pricing import bs_greeks, bs_price
from qr.studies.e040_put_credit_spread import (
    cvar_monthly,
    last_third_sharpe,
    verdict,
    with_shock,
)

DTE = (25, 35, 45)
SPREAD = (Leg("call", 1, DTE, moneyness=0.0), Leg("call", -1, DTE, moneyness=0.03))
DAYS = pd.bdate_range("2020-01-02", "2020-03-31")
EXP = pd.to_datetime(["2020-02-07", "2020-02-21", "2020-03-06", "2020-03-20", "2020-04-03"])


def market(path=lambda i: 100.0, half=0.05, edit=None, div=None, r=0.0, sig=0.2, days=DAYS):
    spot = np.array([path(i) for i in range(len(days))], float)
    rows = []
    for d, s in zip(days, spot, strict=True):
        for e in EXP:
            n = (e - d).days
            if not 0 < n <= 60:
                continue
            for k in np.arange(85.0, 126.0):
                p = float(bs_price(s, k, n / 365, 0.0, sig))
                g = bs_greeks(s, k, n / 365, 0.0, sig)["delta"]
                rows.append((d, e, e, n, k, "call", max(p - half, 0.0), p + half, 0 if p > half else 2, g))
    c = pd.DataFrame(rows, columns=["d", "expiration", "last_trade", "dte", "strike", "type", "bid", "ask", "motivos", "delta"])
    if edit:
        c = edit(c)
    u = pd.DataFrame({"close": spot, "div": 0.0, "r": r}, index=days)
    for k, v in (div or {}).items():
        u.loc[k, "div"] = v
    return Market(c, u)


def rules(**kw):
    return Rules(**{"legs": SPREAD, "costs": Costs(minimo_por_orden=0.0), **kw})


def px(d, e, k, s, half=0.05, side=0, sig=0.2):
    return float(bs_price(s, k, (pd.Timestamp(e) - pd.Timestamp(d)).days / 365, 0.0, sig)) + side * half


def test_selects_on_t_and_fills_on_next_day_at_bid_ask():
    # el spot salta el día 2: los strikes son los del día 1 y los precios, los del día 2
    res = run_options(market(lambda i: 100.0 if i == 0 else 102.0), rules())
    t = res.trades.iloc[0]
    assert (t["senal"], t["entrada"], t["vencimiento"]) == (DAYS[0], DAYS[1], EXP[0])  # 36 días, el más cercano a 35
    assert t["strikes"] == [100.0, 103.0]
    want = px(DAYS[1], EXP[0], 100, 102, side=1) - px(DAYS[1], EXP[0], 103, 102, side=-1)
    assert t["debito"] == pytest.approx(want)


def test_time_exit_on_first_session_within_limit():
    t = run_options(market(), rules(profit_frac=None)).trades.iloc[0]
    assert t["motivo"] == "plazo"
    assert t["salida"] == pd.Timestamp("2020-01-31")  # vence el 7-feb: 7 días
    want = px(t["salida"], EXP[0], 100, 100, side=-1) - px(t["salida"], EXP[0], 103, 100, side=1)
    assert t["valor_salida"] == pytest.approx(want)


def test_profit_exit_is_signalled_on_t_and_filled_on_next_day():
    jump = 6
    res = run_options(market(lambda i: 100.0 if i < jump else 112.0), rules())
    t = res.trades.iloc[0]
    assert t["motivo"] == "beneficio" and t["salida"] == DAYS[jump + 1]


def test_size_respects_risk_with_fees_and_is_integer():
    c = Costs(minimo_por_orden=1.0, tasas_por_contrato=0.05)
    t = run_options(market(), rules(costs=c)).trades.iloc[0]
    assert isinstance(int(t["contratos"]), int) and t["riesgo"] <= 0.02 * 100_000
    one_more = (t["contratos"] + 1) * (t["perdida_max"] * 100)
    assert one_more + 2 * t["costes_entrada"] > 0.02 * 100_000


def test_not_enough_capital_is_recorded():
    res = run_options(market(), rules(capital=5_000.0))
    assert res.trades.empty
    assert set(res.months["resultado"]) == {"capital_insuficiente"}
    assert (res.equity == 5_000.0).all()


def test_equity_reconciles_with_trades_and_interest():
    res = run_options(market(lambda i: 100 + 0.1 * i), rules())
    assert res.equity.iloc[-1] == pytest.approx(100_000 + res.trades["pnl"].sum())
    flat = run_options(market(r=0.05), rules(capital=5_000.0))
    grown = 5_000 * np.prod(1 + 0.05 * np.diff(DAYS).astype("timedelta64[D]").astype(int) / 365)
    assert flat.equity.iloc[-1] == pytest.approx(grown)


def test_commission_minimum_and_low_premium_tier():
    c = Costs(0.65, ((0.05, 0.25), (0.10, 0.50)), 1.0, 0.05, 0.0)
    assert c.order(2.0, 1, False) == pytest.approx(1.05)
    assert c.order(2.0, 10, False) == pytest.approx(7.0)
    assert c.order(0.04, 10, False) == pytest.approx(3.0)
    assert c.order(0.10, 10, False) == pytest.approx(7.0)


def _drop(day, strike):
    return lambda c: c[~((c["d"] == day) & (c["strike"] == strike))]


def test_missing_entry_quote_waits_and_is_logged():
    t = run_options(market(edit=_drop(DAYS[1], 103.0)), rules())
    assert t.trades.iloc[0]["entrada"] == DAYS[2]
    assert (DAYS[1], "falta_cotizacion_entrada") in set(zip(t.events["fecha"], t.events["evento"], strict=True))


def test_missing_exit_quote_waits_and_is_logged():
    d = pd.Timestamp("2020-01-31")
    res = run_options(market(edit=_drop(d, 100.0)), rules(profit_frac=None))
    assert res.trades.iloc[0]["salida"] == pd.Timestamp("2020-02-03")
    assert "falta_cotizacion_salida" in set(res.events["evento"])


def test_wide_quote_is_paid_not_skipped():
    d = pd.Timestamp("2020-01-31")

    def edit(c):
        m = (c["d"] == d) & (c["strike"] == 100.0)
        c.loc[m, "bid"] *= 0.5
        c.loc[m, "motivos"] = 8
        return c
    t = run_options(market(edit=edit), rules(profit_frac=None)).trades.iloc[0]
    assert t["salida"] == d
    assert t["valor_salida"] < px(d, EXP[0], 100, 100) - px(d, EXP[0], 103, 100) - 0.5


def test_no_lookahead_future_changes_do_not_alter_the_past():
    cut = 25
    a = run_options(market(lambda i: 100 + 0.2 * i), rules())
    b = run_options(market(lambda i: 100 + 0.2 * i if i <= cut else 90.0), rules())
    pd.testing.assert_series_equal(a.equity.iloc[:cut + 1], b.equity.iloc[:cut + 1])


def test_closes_before_ex_dividend_when_assignment_is_likely():
    ex = DAYS[10]
    t = run_options(market(lambda i: 100.0 if i < 5 else 110.0, div={ex: 1.0}), rules(profit_frac=None)).trades.iloc[0]
    assert t["motivo"] == "dividendo" and t["salida"] == DAYS[9]


def test_short_call_out_of_the_money_ignores_dividend():
    t = run_options(market(div={DAYS[10]: 1.0}), rules(profit_frac=None)).trades.iloc[0]
    assert t["motivo"] == "plazo"


def test_late_jump_before_ex_date_means_assignment_and_pays_dividend():
    # la call vendida entra en dinero en la propia víspera: ya no hay sesión para cerrar
    ex, s = DAYS[10], 112.0
    t = run_options(market(lambda i: 100.0 if i < 9 else s, div={ex: 1.0}), rules(profit_frac=None)).trades.iloc[0]
    assert t["motivo"] == "asignacion" and t["salida"] == ex
    assert t["valor_salida"] == pytest.approx(px(ex, EXP[0], 100, s, side=-1) - (s - 103.0 + 1.0))


def test_mid_execution_is_never_worse():
    a = run_options(market(), rules()).trades.iloc[0]
    b = run_options(market(), rules(price="medio")).trades.iloc[0]
    assert b["debito"] == pytest.approx(a["debito"] - 0.10)
    assert b["valor_salida"] == pytest.approx(a["valor_salida"] + 0.10)


def test_payoff_extremes_of_other_structures():
    d = DTE
    condor = [Leg("put", 1, d, 0), Leg("put", -1, d, 0), Leg("call", -1, d, 0), Leg("call", 1, d, 0)]
    assert payoff_extremes(condor, [90, 95, 105, 110], -1.5) == (1.5, 3.5)
    assert payoff_extremes([Leg("call", -1, d, 0)], [100], -2.0) == (2.0, np.inf)
    assert payoff_extremes([Leg("call", 1, d, 0)], [100], 2.0) == (np.inf, 2.0)


def test_put_credit_spread_sized_by_width_minus_credit():
    legs = (Leg("call", -1, DTE, moneyness=0.0), Leg("call", 1, DTE, moneyness=0.03))  # crédito con calls
    t = run_options(market(), rules(legs=legs)).trades.iloc[0]
    assert t["debito"] < 0
    assert t["perdida_max"] == pytest.approx(3 + t["debito"])


def test_strike_by_delta():
    legs = (Leg("call", 1, DTE, delta=0.5), Leg("call", -1, DTE, delta=0.25))
    k1, k2 = run_options(market(), rules(legs=legs)).trades.iloc[0]["strikes"]
    assert k1 in (100.0, 101.0) and 103 <= k2 <= 106


def test_locked_sample_cannot_be_opened():
    cfg = {"muestras": {"a": ["2008-01-02", "2018-12-31"], "b": ["2022-01-03", "2025-12-12"]}, "muestras_abiertas": ["a"]}
    assert open_sample(cfg, "a") == ("2008-01-02", "2018-12-31")
    with pytest.raises(LockedSample):
        open_sample(cfg, "b")


def test_same_delta_reference_has_spy_sharpe():
    from qr.backtest.metrics import sharpe
    from qr.studies.e038_backtest import versus_same_delta

    rng = np.random.default_rng(0)
    path = 100 * np.exp(np.cumsum(rng.normal(0.0005, 0.01, len(DAYS))))
    m = market(lambda i: path[i], r=0.02)
    m.und["adj_close"] = m.und["close"]
    res = run_options(m, rules())
    out = versus_same_delta(res, m, cost_bps=0.0, n_boot=50)
    spy = sharpe(m.und["close"].pct_change().iloc[1:], rf=res.rf)
    assert out["delta_media_fija"]["sharpe"] == pytest.approx(spy, abs=0.05)
    assert out["delta_media"] == pytest.approx(res.delta.mean())


# --- put credit spread ([040])

PUTS = (Leg("put", -1, DTE, moneyness=-0.03), Leg("put", 1, DTE, moneyness=-0.06))


def put_market(path=lambda i: 100.0, edit=None, r=0.0, half=0.05):
    m = market(path, half=half, r=r)
    c = m._c.copy()
    s = c["d"].map(m.und["close"]).to_numpy()
    n, k = c["dte"].to_numpy(), c["strike"].to_numpy()
    p = np.array([float(bs_price(a, b, x / 365, 0.0, 0.2, kind="put")) for a, b, x in zip(s, k, n, strict=True)])
    c = c.assign(type="put", bid=np.maximum(p - half, 0.0), ask=p + half, motivos=np.where(p > half, 0, 2),
                 delta=c["delta"] - 1)
    return Market(edit(c) if edit else c, m.und)


def put_rules(**kw):
    return rules(**{"legs": PUTS, "profit_frac": None, "entry": "vencimiento_mensual", "sell_worthless_at_zero": True, **kw})


def test_monthly_schedule_uses_third_friday_and_skips_incomplete():
    s = monthly_schedule(pd.bdate_range("2020-01-02", "2020-03-31"), 35)
    # el de enero empezaba antes de la muestra; 21-feb y 20-mar menos 35 días
    assert s == {pd.Timestamp("2020-01-17"): pd.Timestamp("2020-02-21"), pd.Timestamp("2020-02-14"): pd.Timestamp("2020-03-20")}
    no_good_friday = pd.bdate_range("2019-01-02", "2019-06-28").drop("2019-04-19")
    assert pd.Timestamp("2019-04-18") in monthly_schedule(no_good_friday, 35).values()


def test_put_spread_monthly_entry_credit_and_exit():
    t = run_options(put_market(), put_rules()).trades
    assert list(t["vencimiento"]) == [pd.Timestamp("2020-02-21"), pd.Timestamp("2020-03-20")]
    a = t.iloc[0]
    assert a["entrada"] == pd.Timestamp("2020-01-20") and a["salida"] == pd.Timestamp("2020-02-14")
    assert a["strikes"] == [97.0, 94.0] and a["debito"] < 0
    assert a["perdida_max"] == pytest.approx(3 + a["debito"])
    assert a["pnl"] > 0  # spot quieto: se queda parte del crédito


def test_put_spread_crash_loses_no_more_than_risk():
    t = run_options(put_market(lambda i: 100.0 if i < 18 else 86.0, half=0.0), put_rules()).trades.iloc[0]
    assert t["pnl"] < 0 and -t["pnl"] <= t["riesgo"] * 1.001


def test_worthless_long_put_is_sold_at_zero_without_waiting():
    out = pd.Timestamp("2020-02-14")

    def edit(c):
        m = (c["d"] == out) & (c["strike"] == 94.0)
        c.loc[m, ["bid", "motivos", "delta"]] = [0.0, 2, np.nan]
        return c
    a = run_options(put_market(edit=edit), put_rules())
    assert a.trades.iloc[0]["salida"] == out
    q = put_market().quote(out, (EXP[1], "put", 97.0))
    assert a.trades.iloc[0]["valor_salida"] == pytest.approx(-q["ask"])
    b = run_options(put_market(edit=edit), put_rules(sell_worthless_at_zero=False)).trades.iloc[0]
    assert b["salida"] > out


def test_deep_itm_short_put_is_closed_when_exercise_pays():
    jump = 18
    t = run_options(put_market(lambda i: 100.0 if i < jump else 86.0, r=0.05, half=0.0), put_rules()).trades.iloc[0]
    assert t["motivo"] == "ejercicio_put" and t["salida"] == DAYS[jump + 1]


def test_put_spread_no_lookahead():
    a = run_options(put_market(lambda i: 100 + 0.1 * i), put_rules())
    for cut in range(12, 60, 6):
        b = run_options(put_market(lambda i, c=cut: 100 + 0.1 * i if i <= c else 80.0), put_rules())
        pd.testing.assert_series_equal(a.equity.iloc[:cut + 1], b.equity.iloc[:cut + 1])


def test_last_third_ignores_earlier_gains():
    ix = pd.bdate_range("2010-01-01", periods=900)
    x = np.where(np.arange(900) < 600, 0.01, -0.001) + np.tile([1e-4, -1e-4], 450)
    assert last_third_sharpe(pd.Series(x, ix), pd.Series(0.0, ix)) < 0


def test_cvar_is_mean_of_worst_months():
    ix = pd.date_range("2010-01-31", periods=40, freq="ME")
    r = pd.Series(np.r_[-0.10, -0.06, np.full(38, 0.01)], ix)
    assert cvar_monthly(r) == pytest.approx(-0.08)


def test_verdict_shock_only_changes_one_day_and_hits_max_loss():
    rng = np.random.default_rng(1)
    path = 100 * np.exp(np.cumsum(rng.normal(0, 0.008, len(DAYS))))
    m = put_market(lambda i: path[i])
    m.und["adj_close"] = m.und["close"]
    res = run_options(m, put_rules())
    v = verdict(res, m, 0.20)
    assert v["desplome"]["perdida_regla"] == pytest.approx(0.02, abs=0.004)
    assert v["condiciones"]["sharpe_con_desplome"][0] < v["condiciones"]["sharpe"][0]
    assert v["pasa"] == all(v["cumple"].values()) and len(v["cumple"]) == 5
    d = pd.Timestamp(v["desplome"]["dia"])
    assert (with_shock(res.returns, d, -0.02) != res.returns).sum() == 1
