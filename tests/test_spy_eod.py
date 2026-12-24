"""Tests de las marcas de calidad con una cadena sintética de precios Black-Scholes."""
import numpy as np
import pandas as pd
import pytest

from qr.options.pricing import bs_price
from qr.options.spy_eod import (
    REASONS,
    HashMismatch,
    connect,
    flag_arbitrage,
    flag_quotes,
    implied_forwards,
    last_trade_days,
    load_config,
    register,
    verify,
)

DAYS = pd.to_datetime(["2020-03-02", "2020-03-03", "2020-03-04"])
EXP = pd.Timestamp("2020-04-17")
R_BEY, SIG = 2.0, 0.2
SPOT = {DAYS[0]: 100.0, DAYS[1]: 102.0, DAYS[2]: 101.0}


def make(tmp_path, edit=None, spot_error=0.0):
    r = 2 * np.log(1 + R_BEY / 200)
    rows = []
    for d in DAYS:
        for k in np.arange(90.0, 111.0):
            for typ in ("call", "put"):
                p = float(bs_price(SPOT[d], k, (EXP - d).days / 365, r, SIG, 0.0, typ))
                rows.append((d, EXP, k, typ, p - 0.01, p + 0.01))
    o = pd.DataFrame(rows, columns=["date", "expiration", "strike", "type", "bid", "ask"])
    if edit:
        o = edit(o)
    for c in ("bid_size", "ask_size", "volume", "open_interest"):
        o[c] = 1
    for c in ("last", "mark", "implied_volatility", "delta"):
        o[c] = 0.0
    u = pd.DataFrame({"date": [d.strftime("%Y-%m-%d") for d in DAYS],
                      "close": [SPOT[d] * (1 + spot_error) for d in DAYS]})
    u["adjusted_close"], u["dividend_amount"] = u["close"], 0.0
    f = pd.DataFrame({"observation_date": ["2020-02-28", "2020-03-02"], "DGS3MO": [str(R_BEY), "."]})
    paths = [str(tmp_path / n) for n in ("o.parquet", "u.parquet", "f.csv")]
    o.to_parquet(paths[0])
    u.to_parquet(paths[1])
    f.to_csv(paths[2], index=False)
    con, cfg = connect("1GB"), load_config()
    register(con, cfg, *paths)
    flag_quotes(con, cfg)
    implied_forwards(con, cfg)
    flag_arbitrage(con, cfg)
    return con, o


def reasons(con, day, strike, typ):
    m = con.sql(f"select motivos from flagged where d = '{day:%Y-%m-%d}' and strike = {strike} "
                f"and type = '{typ}'").fetchall()
    return {name for name, bit in REASONS.items() if m[0][0] & bit}


def setter(day, strike, typ, bid, ask):
    def f(o):
        o.loc[(o["date"] == day) & (o["strike"] == strike) & (o["type"] == typ), ["bid", "ask"]] = [bid, ask]
        return o
    return f


def test_clean_chain_has_no_flags_and_recovers_forward(tmp_path):
    con, o = make(tmp_path)
    assert con.sql("select count(*), sum(motivos) from flagged").fetchall()[0] == (len(o), 0)
    f = con.sql("select * from fwd order by d").df()
    r = 2 * np.log(1 + R_BEY / 200)
    np.testing.assert_allclose(f["r"], r)
    np.testing.assert_allclose(f["forward"], f["spot"] * np.exp(r * f["dte"] / 365), rtol=1e-9)
    np.testing.assert_allclose(f["spot_implied"], f["spot"], rtol=1e-9)


@pytest.mark.parametrize("bid, ask, want", [
    (0.0, 0.05, "sin_bid"), (3.0, 3.0, "cruzada_o_bloqueada"), (3.1, 3.0, "cruzada_o_bloqueada"),
    (2.0, 4.0, "horquilla")])
def test_quote_flags(tmp_path, bid, ask, want):
    con, o = make(tmp_path, setter(DAYS[0], 100.0, "call", bid, ask))
    assert reasons(con, DAYS[0], 100.0, "call") == {want}
    assert con.sql("select count(*) from flagged").fetchall()[0][0] == len(o)  # no se pierde ninguna fila


def test_cheap_option_with_one_tick_spread_is_kept(tmp_path):
    con, _ = make(tmp_path, setter(DAYS[0], 110.0, "call", 0.05, 0.10))  # 67 % relativo, 5 centavos
    assert "horquilla" not in reasons(con, DAYS[0], 110.0, "call")


def test_below_intrinsic_is_arbitrage(tmp_path):
    con, _ = make(tmp_path, setter(DAYS[0], 90.0, "call", 8.0, 8.1))  # intrínseco 10
    assert "arbitraje_cota" in reasons(con, DAYS[0], 90.0, "call")


def test_put_bid_above_strike_is_arbitrage(tmp_path):
    con, _ = make(tmp_path, setter(DAYS[0], 90.0, "put", 91.0, 91.5))
    assert "arbitraje_cota" in reasons(con, DAYS[0], 90.0, "put")


def test_vertical_arbitrage_flags_both_legs(tmp_path):
    con, _ = make(tmp_path, setter(DAYS[0], 105.0, "call", 3.6, 3.7))  # más cara que la de 104
    assert "arbitraje_vertical" in reasons(con, DAYS[0], 104.0, "call")
    assert "arbitraje_vertical" in reasons(con, DAYS[0], 105.0, "call")
    assert reasons(con, DAYS[1], 105.0, "call") == set()


def test_spot_mismatch_flags_the_day(tmp_path):
    con, _ = make(tmp_path, spot_error=0.01)
    d = con.sql("select gap_bps, flag_gap from days").df()
    assert d["flag_gap"].all()
    np.testing.assert_allclose(d["gap_bps"], 1e4 * (1 / 1.01 - 1), rtol=1e-6)


def test_day_without_session_is_flagged_not_dropped(tmp_path):
    def edit(o):
        x = o[o["date"] == DAYS[0]].head(2).copy()
        x["date"] = pd.Timestamp("2020-03-01")  # domingo
        return pd.concat([o, x], ignore_index=True)
    con, _ = make(tmp_path, edit)
    assert con.sql("select count(*) from flagged where motivo = 'sesion_invalida'").fetchall()[0][0] == 2


def test_stale_day_is_flagged(tmp_path):
    def edit(o):
        a = o[o["date"] == DAYS[0]].set_index(["strike", "type"])[["bid", "ask"]]
        m = o["date"] == DAYS[1]
        o.loc[m, ["bid", "ask"]] = a.loc[list(zip(o[m]["strike"], o[m]["type"], strict=True))].to_numpy()
        return o
    con, _ = make(tmp_path, edit)
    assert con.sql("select flag_repeated from days order by d").df()["flag_repeated"].tolist() == [False, True, False]


def test_saturday_expiration_trades_until_friday_and_good_friday_until_thursday():
    known = pd.DatetimeIndex(["2008-01-02", "2008-03-20", "2008-03-24"])
    e = last_trade_days(pd.Series(pd.to_datetime(["2008-03-22", "2030-01-19"])), known)
    assert e["last_trade"].tolist() == [pd.Timestamp("2008-03-20"), pd.Timestamp("2030-01-18")]


def test_verify_rejects_a_modified_file(tmp_path):
    (tmp_path / "x").write_bytes(b"abc")
    good = "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    verify(tmp_path, {"x": good})
    with pytest.raises(HashMismatch):
        verify(tmp_path, {"x": "0" * 64})
