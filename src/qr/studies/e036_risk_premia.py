"""[036] Cartera de primas de riesgo: tendencia, carry, put write y defensiva cubierta (RESEARCH_LOG [036])."""
from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from qr.backtest.costs import cost_vector
from qr.backtest.engine import BacktestResult, run_backtest
from qr.backtest.metrics import drawdown, sharpe
from qr.data.cboe import load_cboe
from qr.data.store import DATA_DIR, ROOT
from qr.data.universe import HOLDOUT_START
from qr.reports import ReportInput, standard_report
from qr.strategies.base import buy_and_hold, periodic_rebalance
from qr.strategies.portfolio import defensive_portfolio
from qr.strategies.risk_premia import (
    CARRY,
    DEFENSIVE,
    LONG_LB,
    SLEEVES,
    TREND,
    risk_premia_portfolio,
)
from qr.studies.e007_options_proxy import clean_level, roll_dates
from qr.studies.e014_aggressive import financing_drag
from qr.validation.bootstrap import (
    _sharpe_rows,
    bootstrap_max_dd_diff,
    stationary_indices,
)
from qr.validation.report import to_jsonable

N_TRIALS = 105
E036_DIR = DATA_DIR / "e036"
REPORTS_DIR = ROOT / "reports"
TICKERS = sorted({*TREND, *CARRY, *DEFENSIVE})
EXTRA_BPS = {"LQD": 5.0, "HYG": 5.0, "EMB": 7.0, "FXA": 8.0, "FXB": 8.0, "FXC": 8.0, "FXE": 8.0, "PUT": 5.0}
PUT_ROLL_COST = 2 * 3.0 / 1e4  # cerrar y abrir una pata al mes, costes de estrés de [007]
HALF = "2016-01-01"


# ---------------------------------------------------------------- datos
def download(out: Path = E036_DIR) -> None:
    """Yahoo hasta 2023-12-31 (el holdout ni se descarga). El PUT de Cboe se copia aparte a raw/cboe/PUT.csv."""
    import yfinance as yf

    out.mkdir(parents=True, exist_ok=True)
    adj, close, div = {}, {}, {}
    for t in [*TICKERS, "^IRX"]:
        h = yf.Ticker(t).history(start="2005-01-01", end=str(HOLDOUT_START.date()), auto_adjust=False)
        if h.empty:
            raise RuntimeError(f"Yahoo no devolvió {t}")
        h.index = h.index.tz_localize(None).normalize()
        adj[t], close[t], div[t] = h["Adj Close"], h["Close"], h["Dividends"]
    for name, d in (("adj", adj), ("close", close), ("div", div)):
        pd.DataFrame(d).sort_index().to_parquet(out / f"{name}.parquet")


def put_net_level(level: pd.Series) -> pd.Series:
    """Nivel de PUT neto del coste del roll mensual (el tercer viernes)."""
    r = level.pct_change()
    rolls = roll_dates(level.index)
    r.loc[rolls[rolls > level.index[0]]] -= PUT_ROLL_COST
    return level.iloc[0] * (1 + r.fillna(0.0)).cumprod()


def carry_signal(close: pd.DataFrame, div: pd.DataFrame, rf_annual: pd.Series) -> pd.DataFrame:
    """Dividendos de 252 sesiones / precio − T-bill. NaN hasta tener 252 sesiones de historia."""
    y = div.where(close.notna()).rolling(LONG_LB).sum() / close
    return y.sub(rf_annual.reindex(close.index).ffill(), axis=0)


def load(src: Path = E036_DIR) -> tuple[pd.DataFrame, pd.DataFrame, pd.Series, dict]:
    adj, close, div = (pd.read_parquet(src / f"{n}.parquet") for n in ("adj", "close", "div"))
    if adj.index.max() >= HOLDOUT_START:
        raise ValueError("los datos entran en el holdout sellado")
    rf = (close["^IRX"].dropna() / 100).rename("rf_annual")
    days = adj["SPY"].dropna().index
    px = adj.loc[days, TICKERS]
    holes = {t: int(px[t].loc[px[t].first_valid_index():].isna().sum()) for t in TICKERS}
    if any(holes.values()):
        raise ValueError(f"huecos en precios: { {k: v for k, v in holes.items() if v} }")
    put, info = clean_level(load_cboe(["PUT"], src)["PUT"], px["SPY"], "PUT")
    missing = days[days >= put.index[0]].difference(put.index)
    info["dias_sin_put"] = [str(d.date()) for d in missing]
    px["PUT"] = put_net_level(put).reindex(days).ffill()
    return px, carry_signal(close.loc[days, list(CARRY)], div.loc[days, list(CARRY)], rf), rf, info


# ---------------------------------------------------------------- backtest
def backtest(px: pd.DataFrame, targets: pd.DataFrame, rf: pd.Series, stress: bool = False) -> BacktestResult:
    """Motor + financiación. En estrés: costes de ETF ×2 y sin interés sobre lo cobrado por los cortos."""
    cols = list(px.columns)
    bps = cost_vector(cols, overrides=EXTRA_BPS) * (2.0 if stress else 1.0)
    res = run_backtest(px, targets, bps, rf)
    drag = financing_drag(res.weights, res.returns.index)
    if stress:
        short = (-res.weights.shift(1).fillna(0.0).clip(upper=0)).sum(axis=1)
        drag = drag + short * res.rf
    return replace(res, returns=res.returns - drag, costs=res.costs + drag)


def constant_spy(px: pd.DataFrame, rf: pd.Series, start, vol: float) -> tuple[BacktestResult, float]:
    """SPY a peso constante (rebalanceo mensual) + T-bills con volatilidad `vol` desde `start`."""
    k = 0.4
    for _ in range(12):
        res = backtest(px[["SPY"]], periodic_rebalance({"SPY": k})(px[["SPY"]]), rf).slice(start)
        k *= vol / res.returns.std()
    return res, k


def sharpe_diff(a: BacktestResult, b: BacktestResult, margin: float = -0.2, n_boot: int = 2000) -> dict:
    d = pd.concat([a.returns - a.rf, b.returns - b.rf], axis=1).dropna().to_numpy()
    ix = stationary_indices(len(d), n_boot)
    boot = _sharpe_rows(d[:, 0][ix], 252) - _sharpe_rows(d[:, 1][ix], 252)
    point = float((_sharpe_rows(d[None, :, 0], 252) - _sharpe_rows(d[None, :, 1], 252))[0])
    return {"diff": point, "ci": [float(x) for x in np.percentile(boot, [2.5, 97.5])],
            "p_mayor_margen": float((boot > margin).mean())}


def _monthly(r: pd.Series) -> pd.Series:
    return (1 + r).groupby(r.index.to_period("M")).prod() - 1


def row(res: BacktestResult, spy: BacktestResult) -> dict:
    s, m = res.summary(), _monthly(res.returns)
    ex, b = res.returns - res.rf, spy.returns - spy.rf
    return {k: s[k] for k in ("sharpe", "cagr", "vol", "max_dd", "max_dd_days", "turnover_annual", "cost_drag_annual",
                              "gross_exposure", "net_exposure")} | {
        "sharpe_sin_costes": sharpe(res.returns + res.costs, rf=res.rf), "peor_mes": float(m.min()), "cvar5_mes": float(-m.nsmallest(int(np.ceil(.05 * len(m)))).mean()),
        "skew_mes": float(m.skew()), "beta_spy": float(ex.cov(b) / b.var()), "corr_spy": float(ex.corr(b))}


def evaluate(px: pd.DataFrame, carry: pd.DataFrame, rf: pd.Series, n_boot: int = 2000) -> tuple[dict, dict]:
    targets = risk_premia_portfolio(carry)(px)
    signal = targets.dropna(how="all").index[0]
    start = px.index[px.index.get_loc(signal) + 2]  # primer día con posición (ejecución en t+1 al cierre)
    R, S = {}, {}
    for store, stress in ((R, False), (S, True)):
        store["cartera"] = backtest(px, targets, rf, stress).slice(start)
        store["spy"] = backtest(px[["SPY"]], buy_and_hold()(px[["SPY"]]), rf, stress).slice(start)
        store["60/40"] = backtest(px[["SPY", "IEF"]], periodic_rebalance({"SPY": .6, "IEF": .4})(px[["SPY", "IEF"]]),
                                  rf, stress).slice(start)
    R["spy_igual_vol"], k = constant_spy(px, rf, start, R["cartera"].returns.std())
    R["005"] = backtest(px[list(TREND)], defensive_portfolio()(px[list(TREND)]), rf).slice(start)
    for s in SLEEVES:
        R[f"solo {s}"] = backtest(px, risk_premia_portfolio(carry, [s])(px), rf).slice(start)
    for s in SLEEVES:
        R[f"sin {s}"] = backtest(px, risk_premia_portfolio(carry, [x for x in SLEEVES if x != s])(px), rf).slice(start)

    c = R["cartera"]
    vs = {b: sharpe_diff(c, R[b], n_boot=n_boot) for b in ("spy", "60/40", "005")}
    dd = {b: bootstrap_max_dd_diff(c.returns, R[b].returns, n_boot) for b in ("spy_igual_vol", "spy")}
    st = {b: S["cartera"].summary()["sharpe"] - S[b].summary()["sharpe"] for b in ("spy", "60/40")}
    crit = {"1_sharpe_parecido": vs["spy"]["diff"] >= 0 and vs["spy"]["p_mayor_margen"] >= 0.8,
            "2_cae_menos_a_igual_vol": dd["spy_igual_vol"]["ci_low"] > 0,
            "3_mejor_que_60_40": vs["60/40"]["diff"] >= 0,
            "4_aguanta_costes": st["spy"] >= 0 and st["60/40"] >= 0}

    solo = pd.DataFrame({s: _monthly(R[f"solo {s}"].returns) for s in SLEEVES} | {"SPY": _monthly(R["spy"].returns)})
    worst = solo["SPY"] <= solo["SPY"].quantile(0.10)
    halves = {name: {k2: r.slice(a, b).summary()["sharpe"] for k2, r in R.items()}
              for name, (a, b) in {"hasta 2015": (None, "2015-12-31"), "desde 2016": (HALF, None)}.items()}
    r6 = R["60/40"]
    k6 = c.returns.std() / r6.returns.std()
    dd6 = float(drawdown(r6.rf + k6 * (r6.returns - r6.rf)).min())
    w = c.weights
    out = {"desde": str(start.date()), "hasta": str(c.returns.index[-1].date()), "n_trials": N_TRIALS,
           "peso_spy_igual_vol": k, "tabla": {k2: row(r, R["spy"]) for k2, r in R.items()},
           "estres": {k2: r.summary()["sharpe"] for k2, r in S.items()}, "estres_dsharpe": st,
           "delta_sharpe": vs, "delta_max_dd": dd, "criterios": crit, "pasa": all(crit.values()),
           "sharpe_mitades": halves, "corr_mensual": solo.corr().to_dict(),
           "media_en_peores_meses_spy": solo[worst].mean().to_dict(), "n_peores_meses": int(worst.sum()),
           "meses_con_tope_bruto": float((targets.dropna(how="all").abs().sum(axis=1) > 1.97).mean()),
           "max_dd_60_40_igual_vol": dd6, "peso_medio_put": float(w["PUT"].mean()),
           "anual": {k2: ((1 + R[k2].returns).groupby(R[k2].returns.index.year).prod() - 1).to_dict()
                     for k2 in ("cartera", "spy", "spy_igual_vol", "60/40")},
           "peso_medio": w.mean().to_dict()}
    return out, R


def figure(R: dict, path: Path) -> None:
    names = {"cartera": ("Cartera de primas", "#1f5fa8", 2.0), "spy_igual_vol": ("SPY a igual volatilidad", "#d1701f", 1.6),
             "60/40": ("60/40", "#5b8c3a", 1.3), "spy": ("SPY", "#8a8a8a", 1.1)}
    fig, ax = plt.subplots(2, 1, figsize=(9, 6.5), sharex=True, height_ratios=[3, 2])
    for k, (lab, col, lw) in names.items():
        r = R[k].returns
        ax[0].plot((1 + r).cumprod(), label=lab, color=col, lw=lw)
        ax[1].plot(100 * drawdown(r), color=col, lw=lw)
    ax[0].set_yscale("log")
    ax[0].set_yticks([0.5, 1, 2, 4], ["0,5", "1", "2", "4"])
    ax[0].minorticks_off()
    ax[0].set_ylabel("Valor de 1 $ (log)")
    ax[1].set_ylabel("Drawdown (%)")
    ax[0].legend(frameon=False)
    for a in ax:
        a.grid(alpha=0.25)
        a.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=140)
    plt.close(fig)


def run(src: Path = E036_DIR, reports_dir: Path = REPORTS_DIR, n_boot: int = 2000) -> int:
    px, carry, rf, quality = load(src)
    out, R = evaluate(px, carry, rf, n_boot)
    out["calidad_put"] = quality
    rep = standard_report(ReportInput(
        id="036", name="Cartera de primas de riesgo", n_trials=N_TRIALS, res=R["cartera"], bench=R["spy"],
        prices=px.bfill(),  # HYG y EMB nacen después: retorno 0 antes de existir
        oos_start=HALF,
        hypothesis="Cuatro primas con pagadores distintos, a igual riesgo, caen menos que SPY con un Sharpe parecido.",
        notes=["Sin parámetros ajustados: IS y OOS son solo mitades (2007-2015 y 2016-2023).",
               "El veredicto de este informe es el de alpha; el pre-registrado para [036] está en e036_risk_premia.json."]),
        reports_dir / "e036", n_boot)
    out["dsr"], out["p_desplazamiento"] = rep["dsr"], rep["p_desplazamiento"]
    (reports_dir / "e036_risk_premia.json").write_text(
        json.dumps(to_jsonable(out), indent=2, ensure_ascii=False, default=lambda x: x.item()), encoding="utf-8")
    figure(R, reports_dir / "figures" / "e036_risk_premia.png")
    with pd.option_context("display.width", 220, "display.max_columns", 30, "display.float_format", "{:.3f}".format):
        print(pd.DataFrame(out["tabla"]).T.to_string())
    for k in ("desde", "peso_spy_igual_vol", "delta_sharpe", "delta_max_dd", "estres", "criterios", "pasa", "dsr",
              "p_desplazamiento", "sharpe_mitades", "media_en_peores_meses_spy", "corr_mensual",
              "meses_con_tope_bruto", "calidad_put"):
        print(k, out[k])
    return 0
