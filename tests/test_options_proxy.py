import numpy as np
import pandas as pd
import pytest

from qr.data.cboe import load_cboe, parse_cboe_csv
from qr.data.store import HoldoutError
from qr.studies.e007_options_proxy import (
    SPECS,
    Spec,
    clean_level,
    evaluate,
    roll_dates,
    strategy_daily,
    vrp_signal,
)


def _csv(dates, values, header="DATE,PUT", preamble=("Cboe disclaimer line", "")):
    body = "\n".join(f"{d:%m/%d/%Y},{v}" for d, v in zip(dates, values))
    return "\n".join([*preamble, header, body])


def test_parse_formats():
    d = pd.bdate_range("2020-01-01", periods=300)
    s = parse_cboe_csv(_csv(d, np.arange(1, 301)), "PUT")
    assert len(s) == 300 and s.iloc[0] == 1 and s.index[0] == d[0]
    ohlc = "DATE,OPEN,HIGH,LOW,CLOSE\n" + "\n".join(f"{x:%m/%d/%Y},1,2,0.5,{i + 10}" for i, x in enumerate(d))
    v = parse_cboe_csv(ohlc, "VIX")
    assert v.iloc[0] == 10
    with pytest.raises(ValueError):
        parse_cboe_csv("sin cabecera\n1,2", "PUT")


def test_load_cuts_holdout(tmp_path):
    d = pd.bdate_range("2023-06-01", "2024-06-28")
    p = tmp_path / "raw" / "cboe"
    p.mkdir(parents=True)
    (p / "PUT.csv").write_text(_csv(d, np.linspace(100, 110, len(d))))
    df = load_cboe(["PUT"], tmp_path)
    assert df.index.max() < pd.Timestamp("2024-01-01")
    with pytest.raises(HoldoutError):
        load_cboe(["PUT"], tmp_path, end="2024-03-01")


def test_roll_dates_third_friday_and_holiday():
    idx = pd.bdate_range("2027-01-01", "2027-02-28")
    assert list(roll_dates(idx)) == [pd.Timestamp("2027-01-15"), pd.Timestamp("2027-02-19")]
    # si el tercer viernes falta (festivo), se usa el día anterior con dato
    assert pd.Timestamp("2027-01-14") in roll_dates(idx.drop(pd.Timestamp("2027-01-15")))


def test_vrp_signal_uses_previous_day_only():
    idx = pd.bdate_range("2020-01-01", "2020-03-31")
    spy = pd.Series(100.0, index=idx) * np.exp(np.cumsum(np.full(len(idx), 0.001)))
    vix = pd.Series(20.0, index=idx)
    rolls = roll_dates(idx)
    r = rolls[-1]
    # el día del roll el VIX colapsa a 0: no debe cambiar la señal de ese roll
    vix_shock = vix.copy()
    vix_shock.loc[r] = 0.0
    assert vrp_signal(vix, spy, rolls).equals(vrp_signal(vix_shock, spy, rolls))
    assert vrp_signal(vix, spy, rolls).loc[r]  # vol realizada ~0 < 20%


def test_costs_once_per_roll_and_flat_earns_rf():
    idx = pd.bdate_range("2020-01-01", "2020-12-31")
    level = pd.Series(np.linspace(100, 110, len(idx)), index=idx)
    spec = Spec("x", "x", "PUT", legs=4, notional=2.0)
    res = strategy_daily(level, 0.0, spec, cost_bps=1.0)
    charged = res.costs[res.costs > 0]
    assert len(charged) == 11  # 12 rolls; el primero solo arranca la serie
    assert np.allclose(charged, 2 * 4 * 1e-4 * 2.0)
    flat = pd.Series(False, index=roll_dates(idx))
    res0 = strategy_daily(level, 0.03, spec, 1.0, signal=flat)
    assert res0.costs.sum() == 0
    assert np.allclose(res0.returns, res0.rf)


def test_evaluate_end_to_end():
    rng = np.random.default_rng(0)
    idx = pd.bdate_range("2005-01-03", "2012-12-31")
    spy = pd.Series(100 * np.exp(np.cumsum(rng.normal(3e-4, 0.012, len(idx)))), index=idx)
    lv = {s: 100 * np.exp(np.cumsum(rng.normal(2e-4, 0.007, len(idx)))) for s in {sp.index for sp in SPECS}}
    lv["VIX"] = 15 + 10 * rng.random(len(idx))
    levels = pd.DataFrame(lv, index=idx)
    out = evaluate(levels, spy, pd.Series(0.02, index=idx), n_boot=50)
    assert set(out) == {s.id for s in SPECS} | {"_data_quality"}
    for k, r in out.items():
        if k.startswith("_"):
            continue
        assert r["gate_paper"] in {"PASA", "NO PASA"}
        assert r["costs"]["estres"]["cost_drag_annual"] > r["costs"]["base"]["cost_drag_annual"] > 0
    assert "diff" in out["007e"]["vs_007a"]


def test_clean_level_trims_gaps_and_neutralizes_jumps():
    idx = pd.bdate_range("2006-01-02", "2010-12-31")
    spy = pd.Series(100 * np.exp(np.cumsum(np.full(len(idx), 2e-4))), index=idx)
    level = spy.copy()
    sparse = level.loc[["2006-01-02", "2006-06-01", "2007-01-03"]]
    level = pd.concat([sparse, level.loc["2007-01-04":]])
    jump = pd.Timestamp("2009-10-16")
    level.loc[jump:] *= 0.8  # salto de nivel que SPY no tiene
    clean, info = clean_level(level, spy)
    assert clean.index[0] == pd.Timestamp("2007-01-03")
    assert len(info["jumps_neutralized"]) == 1
    r = clean.pct_change()
    assert abs(r.loc[jump]) < 1e-12
    assert np.allclose(r.loc["2009-10-19":], spy.pct_change().loc["2009-10-19":])


def test_clean_level_keeps_flat_index_on_crash_day():
    idx = pd.bdate_range("2008-01-02", "2008-12-31")
    spy = pd.Series(100.0, index=idx)
    crash = idx[100]
    spy.loc[crash:] *= 0.89  # SPY -11% en un día
    flat = pd.Series(100.0, index=idx)  # delta ~0 (condor, collar con la put ITM): legítimo
    clean, info = clean_level(flat, spy)
    assert info["jumps_neutralized"] == []
    assert clean.equals(flat)


def test_evaluate_leaves_vix_untouched_and_filter_trades():
    rng = np.random.default_rng(1)
    idx = pd.bdate_range("2005-01-03", "2012-12-31")
    spy = pd.Series(100 * np.exp(np.cumsum(rng.normal(3e-4, 0.01, len(idx)))), index=idx)
    lv = {s: 100 * np.exp(np.cumsum(rng.normal(2e-4, 0.006, len(idx)))) for s in {sp.index for sp in SPECS}}
    lv["VIX"] = 20 * np.exp(rng.normal(0, 0.15, len(idx)))  # saltos diarios > 10%: no deben tocarse
    out = evaluate(pd.DataFrame(lv, index=idx), spy, pd.Series(0.02, index=idx), n_boot=50)
    assert "VIX" not in out["_data_quality"]
    assert out["007e"]["costs"]["estres"]["exposure"] > 0.5
