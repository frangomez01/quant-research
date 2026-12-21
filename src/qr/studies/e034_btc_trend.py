"""[034] Tendencia en BTC desde 2014: SMA 20/50, media de cinco filtros de SMA y walk-forward."""
from __future__ import annotations

import json

import pandas as pd

from qr.backtest.costs import cost_vector
from qr.backtest.engine import BacktestResult, run_backtest
from qr.data.coinmetrics import load_btc
from qr.data.store import DATA_DIR, ROOT, load_prices, load_rf
from qr.reports import ReportInput, comparison_table, standard_report
from qr.strategies.base import buy_and_hold, periodic_rebalance
from qr.strategies.baselines import sma_cross
from qr.strategies.price_vs_sma import price_above_sma, sma_ensemble
from qr.validation.bootstrap import bootstrap_max_dd_diff, bootstrap_sharpe_diff
from qr.validation.report import to_jsonable
from qr.validation.splits import Fold
from qr.validation.walkforward import WalkForwardResult, walk_forward_backtest

N_TRIALS = 71
STRESS = 3.0
P = 365
TICKER = "BTC-USD"
START, SEEN = "2014-01-01", "2018-01-01"  # evaluación; desde SEEN, periodo ya visto en [027]
TRAIN_START = "2011-03-01"
WINDOWS = (10, 20, 50, 100, 200)
REPORTS = ROOT / "reports" / "e034"
E027_STORE = DATA_DIR / "e027"  # Yahoo y ^IRX, ya versionados
NAMES = {"a": "SMA 20/50", "b": "Media de precio > SMA(10, 20, 50, 100, 200)", "c": "Precio > SMA(n), n por walk-forward"}
HYP = ("sin flujos de caja que anclen el valor, los inversores aprenden del propio precio y la información "
       "se incorpora despacio; las entradas de minoristas y las liquidaciones alargan los movimientos.")


def yearly_folds(index: pd.DatetimeIndex, first_year: int, last_year: int, train_start: str) -> list[Fold]:
    """Test = año natural; train = todo lo anterior desde train_start."""
    ts = index[index >= pd.Timestamp(train_start)][0]
    out = []
    for y in range(first_year, last_year + 1):
        te = index[index.year == y]
        out.append(Fold(ts, index[index < te[0]][-1], te[0], te[-1]))
    return out


def walk_forward(px: pd.DataFrame, costs, rf, first_year: int = 2014, train_start: str = TRAIN_START) -> WalkForwardResult:
    folds = yearly_folds(px.index, first_year, px.index[-1].year, train_start)
    return walk_forward_backtest(px, price_above_sma, [{"n": n} for n in WINDOWS], folds, costs, rf, periods=P)


def backtests(px: pd.DataFrame, rf: pd.Series, mult: float = 1.0) -> dict[str, BacktestResult]:
    c = cost_vector([TICKER], mult)
    return {"a": run_backtest(px, sma_cross(20, 50)(px), c, rf, periods=P),
            "b": run_backtest(px, sma_ensemble(WINDOWS)(px), c, rf, periods=P),
            "bh": run_backtest(px, buy_and_hold()(px), c, rf, periods=P)}


def _ex(r: BacktestResult) -> pd.Series:
    return r.returns - r.rf


def compare(res: BacktestResult, bench: BacktestResult, n_boot: int) -> dict:
    s, b = res.summary(), bench.summary()
    d = bootstrap_sharpe_diff(_ex(res), _ex(bench), n_boot, periods=P)
    return {"desde": s["start"], "hasta": s["end"], "sharpe": s["sharpe"], "sharpe_bh": b["sharpe"],
            "dsharpe": d["diff"], "ic": [d["ci_low"], d["ci_high"]], "max_dd": s["max_dd"], "max_dd_bh": b["max_dd"],
            "cagr": s["cagr"], "cagr_bh": b["cagr"]}


def risk_tool(res: BacktestResult, px: pd.DataFrame, rf: pd.Series, n_boot: int) -> dict:
    """ΔMaxDD frente a BTC con exposición constante igual a la media de la regla."""
    expo = float(res.weights[TICKER].mean())
    ctl = run_backtest(px, periodic_rebalance({TICKER: expo})(px), cost_vector([TICKER]), rf, periods=P)
    ctl = ctl.slice(res.returns.index[0], res.returns.index[-1])
    dd = bootstrap_max_dd_diff(res.returns, ctl.returns, n_boot)
    c = ctl.summary()
    return {"exposicion": expo, "max_dd": res.summary()["max_dd"], "max_dd_control": c["max_dd"],
            "cagr": res.summary()["cagr"], "cagr_control": c["cagr"], "sharpe_control": c["sharpe"], "delta_max_dd": dd}


def run(n_boot: int = 2000) -> dict:
    px, rf = load_btc(), load_rf(E027_STORE)
    base, stress = backtests(px, rf), backtests(px, rf, STRESS)
    wf = walk_forward(px, cost_vector([TICKER]), rf)
    base["c"] = wf.oos
    # estrés: mismas n elegidas con costes base, cobradas a ×3 (los costes no afectan a los pesos)
    extra = wf.oos.costs * (STRESS - 1)
    stress["c"] = BacktestResult(wf.oos.returns - extra, wf.oos.gross, wf.oos.costs * STRESS, wf.oos.turnover,
                                 wf.oos.weights, wf.oos.rf, P)
    bh = base["bh"]
    reports, out = [], {"n_trials": N_TRIALS, "reglas": {}}
    for k in "abc":
        res = base[k].slice(START)
        r = standard_report(ReportInput(
            id=f"034{k}", name=f"{NAMES[k]} — BTC", hypothesis=HYP, res=res, bench=bh.slice(START), n_trials=N_TRIALS,
            prices=px, stress=stress[k].slice(START), stress_mult=STRESS, oos_start=SEEN,
            notes=["Datos: PriceUSD de Coin Metrics (CC BY-NC 4.0).",
                   "OJO: aquí 'IS' (2014-2017) es lo NO visto antes en el proyecto y 'OOS' (2018-2023) lo ya visto en [027]."]),
            REPORTS / f"034{k}", n_boot=n_boot)
        reports.append(r)
        tr = {"2014-2017 (no visto)": compare(res.slice(None, "2017-12-31"), bh.slice(START, "2017-12-31"), n_boot),
              "2018-2023 (visto)": compare(res.slice(SEEN), bh.slice(SEEN), n_boot),
              "desde 2014-09-17": compare(res.slice("2014-09-17"), bh.slice("2014-09-17"), n_boot)}
        if k != "c":
            pre = slice(TRAIN_START, "2013-12-31")
            tr["2011-03 a 2013-12"] = compare(base[k].slice(pre.start, pre.stop), bh.slice(pre.start, pre.stop), n_boot)
        rt = risk_tool(res, px, rf, n_boot)
        cond = {"dd_vs_exposicion_constante": rt["delta_max_dd"]["ci_low"] > 0,
                "p_desplazamiento<0.05": r["p_desplazamiento"] < 0.05,
                "dsharpe>0 en las dos mitades": all(tr[t]["dsharpe"] > 0 for t in list(tr)[:2])}
        out["reglas"][f"034{k}"] = {"veredicto": r["veredicto"], "tramos": tr, "riesgo": rt, "secundario": cond,
                                    "herramienta_de_riesgo": all(cond.values())}
    out["walk_forward"] = wf.folds.assign(params=[p["n"] for p in wf.folds["params"]]).to_dict(orient="records")
    # contraste con Yahoo, 034a y 034b (la 034c necesita historia anterior a 2014)
    py = load_prices([TICKER], data_dir=E027_STORE)
    yb = backtests(py, rf)
    ready = py.index[max(WINDOWS)]
    both = pd.concat([px[TICKER].pct_change(), py[TICKER].pct_change()], axis=1, join="inner").dropna()
    out["yahoo"] = {"corr_retornos": float(both.corr().iloc[0, 1])}
    for k in "ab":
        out["yahoo"][f"034{k}"] = compare(yb[k].slice(ready), yb["bh"].slice(ready), n_boot)
        out["yahoo"][f"034{k}_coinmetrics"] = compare(base[k].slice(ready), bh.slice(ready), n_boot)
    t = comparison_table(reports)
    t.to_csv(REPORTS / "comparison.csv", index=False)
    out["tabla"] = t.to_dict(orient="records")
    (ROOT / "reports" / "e034_btc_trend.json").write_text(
        json.dumps(to_jsonable(out), indent=1, ensure_ascii=False, default=str), encoding="utf-8")
    return out
