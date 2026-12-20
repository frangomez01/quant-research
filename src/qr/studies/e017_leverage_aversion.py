"""[017] Paridad de riesgo, sectores defensivos y satélite de venta de VIX (RESEARCH_LOG [017]).

Criterio y métrica de [014] (CAGR@DD frente a SPY). 017c necesita datos que se descargan en el PC:
`python scripts/e017_leverage_aversion.py --download` (VIX3M de Cboe y SVXY de Yahoo).
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from qr.backtest.costs import cost_vector
from qr.backtest.engine import rf_per_period, run_backtest
from qr.data import load_prices, load_rf
from qr.data.cboe import cboe_path, download_cboe, parse_cboe_csv
from qr.data.store import DATA_DIR, ROOT
from qr.data.universe import HOLDOUT_START
from qr.studies import e014_aggressive as e14
from qr.validation.bootstrap import bootstrap_sharpe_diff
from qr.validation.report import to_jsonable
from qr.validation.stats import dsr

N_TRIALS = 38
REPORTS_DIR = ROOT / "reports"
SVXY_PATH = DATA_DIR / "raw" / "e017" / "SVXY.csv"
SVXY_BPS = 5.0


def inverse_vol_monthly(vol_lookback: int = 60, periods: int = 252):
    def f(prices: pd.DataFrame) -> pd.DataFrame:
        vol = prices.pct_change().rolling(vol_lookback).std() * np.sqrt(periods)
        iv = 1.0 / vol
        w = iv.div(iv.sum(axis=1), axis=0)
        per = prices.index.to_period("M")
        first = np.r_[True, per[1:] != per[:-1]] & w.notna().all(axis=1).to_numpy()
        out = pd.DataFrame(np.nan, index=prices.index, columns=prices.columns)
        out.loc[first] = w.loc[first].to_numpy()
        return out
    return f


def equal_weight_monthly(prices: pd.DataFrame) -> pd.DataFrame:
    per = prices.index.to_period("M")
    first = np.r_[True, per[1:] != per[:-1]]
    out = pd.DataFrame(np.nan, index=prices.index, columns=prices.columns)
    out.loc[first] = 1.0 / prices.shape[1]
    return out


def vix_satellite_targets(contango: pd.Series, index: pd.DatetimeIndex, core: float = 0.85,
                          sat: float = 0.15) -> pd.DataFrame:
    """Pesos [SPY, SVXY] decididos al cierre de t; se rebalancea al cambiar la señal y el primer día de mes."""
    sig = contango.reindex(index).astype(float)
    per = index.to_period("M")
    first = pd.Series(np.r_[True, per[1:] != per[:-1]], index=index)
    change = sig.ne(sig.shift(1))
    tg = pd.DataFrame({"SPY": core, "SVXY": sat * sig}, index=index)
    return tg.where((first | change) & sig.notna())


def download(data_dir: Path = DATA_DIR) -> None:
    download_cboe(["VIX3M", "VIX"], data_dir, refresh=True)
    import yfinance as yf
    df = yf.download("SVXY", start="2011-01-01", end=str(HOLDOUT_START.date()), auto_adjust=True, progress=False)
    close = df["Close"].squeeze().rename("adj_close")
    SVXY_PATH.parent.mkdir(parents=True, exist_ok=True)
    close.to_frame().to_csv(SVXY_PATH, index_label="date")


def load_svxy_vix() -> tuple[pd.Series, pd.Series]:
    svxy = pd.read_csv(SVXY_PATH, index_col="date", parse_dates=True)["adj_close"]
    vix = parse_cboe_csv(cboe_path("VIX").read_text(encoding="utf-8"), "VIX")
    vix3m = parse_cboe_csv(cboe_path("VIX3M").read_text(encoding="utf-8"), "VIX3M")
    both = pd.concat([vix.rename("VIX"), vix3m.rename("VIX3M")], axis=1, join="inner").dropna()
    contango = (both["VIX"] < both["VIX3M"]).astype(float)
    return svxy.loc[svxy.index < HOLDOUT_START], contango.loc[contango.index < HOLDOUT_START]


def series(include_vix: bool = True) -> tuple[dict[str, pd.Series], dict]:
    rf_ann = load_rf()
    out, extra = {}, {}
    px = load_prices(["SPY", "TLT", "GLD", "DBC"])
    tg = inverse_vol_monthly()(px)
    s = tg.dropna(how="all").index[0]
    res = run_backtest(px, tg, cost_vector(list(px)), rf_ann).slice(s)
    out["017a paridad de riesgo"] = res.returns
    extra["017a paridad de riesgo"] = {"pesos_medios": res.weights.mean().round(3).to_dict()}

    sec = load_prices(["XLP", "XLU", "XLV"])
    res = run_backtest(sec, equal_weight_monthly(sec), cost_vector(list(sec)), rf_ann)
    out["017b sectores defensivos"] = res.returns

    if include_vix:
        svxy, contango = load_svxy_vix()
        spy = load_prices(["SPY"])["SPY"]
        both = pd.concat([spy, svxy.rename("SVXY")], axis=1, join="inner").dropna()
        tg = vix_satellite_targets(contango, both.index)
        s = tg.dropna(how="all").index[0]
        res = run_backtest(both, tg, pd.Series({"SPY": 3.0, "SVXY": SVXY_BPS}), rf_ann).slice(s)
        out["017c SPY + satélite VIX"] = res.returns
        r_sv = both["SVXY"].pct_change()
        extra["017c SPY + satélite VIX"] = {
            "dias_en_contango": float(contango.reindex(both.index).mean()),
            "peores_dias": {str(d.date()): round(float(x), 4) for d, x in res.returns.nsmallest(5).items()},
            "svxy_peor_dia": float(r_sv.min()), "svxy_peor_dia_fecha": str(r_sv.idxmin().date())}
    return out, extra


def run(reports_dir: Path = REPORTS_DIR, n_boot: int = 1000, include_vix: bool = True) -> int:
    rf_ann = load_rf()
    spy_px = load_prices(["SPY"])["SPY"]
    spy = spy_px.pct_change().iloc[1:]
    rf_d = rf_per_period(spy_px.index, rf_ann).iloc[1:]
    ser, extra = series(include_vix)
    results = {}
    for k, r in ser.items():
        v = e14.evaluate(k, r, spy, rf_d, n_boot, extra=extra.get(k))
        v.pop("equity_L")
        ix = r.index.intersection(spy.index)
        exc, bexc = r.loc[ix] - rf_d.loc[ix], spy.loc[ix] - rf_d.loc[ix]
        v["dsr"] = float(dsr(exc, N_TRIALS))
        v["dsharpe"] = bootstrap_sharpe_diff(exc, bexc, n_boot)
        y = pd.DataFrame({"estrategia": (1 + r).groupby(r.index.year).prod() - 1,
                          "SPY": (1 + spy.loc[ix]).groupby(ix.year).prod() - 1})
        v["por_anio"] = y.round(3).to_dict("index")
        results[k] = v
    reports_dir.mkdir(parents=True, exist_ok=True)
    (reports_dir / "e017_leverage_aversion.json").write_text(
        json.dumps(to_jsonable(results), indent=2, default=str, ensure_ascii=False), encoding="utf-8")
    cols = ["desde", "sharpe", "sharpe_spy", "dsr", "maxdd_1x", "L_star", "cagr_L", "cagr_spy", "dcagr",
            "dcagr_ci", "skew_m", "skew_m_spy", "exceso_mensual_medio_L", "pasa"]
    with pd.option_context("display.width", 250, "display.max_columns", 30):
        print(pd.DataFrame(results).T[cols].to_string())
    for k, v in results.items():
        print(k, "ΔSharpe", {a: round(b, 3) for a, b in v["dsharpe"].items() if a != "n_boot"}, v.get("pesos_medios", ""),
              {a: v[a] for a in ("dias_en_contango", "peores_dias", "svxy_peor_dia", "svxy_peor_dia_fecha") if a in v})
    return 0
