"""[035] IBS en QQQ con señal a las 15:45 y ejecución MOC (RESEARCH_LOG [035]).

Datos: 5 min RTH de IBKR (data/raw/ibkr/5m/QQQ_5m.parquet) para la señal; cierre oficial y retorno total de Yahoo.
Salida: reports/e035/{report.md,report.json,*.png}, reports/e035_ibs_moc.json
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from qr.backtest.costs import COST_BPS
from qr.backtest.engine import BacktestResult, run_backtest
from qr.broker.rth_bars import DIR_5M
from qr.data.store import DATA_DIR, ROOT, frame_hash
from qr.data.universe import HOLDOUT_START
from qr.reports import ReportInput, standard_report
from qr.strategies.ibs_moc import ibs_at, quality, session_frame, targets
from qr.validation.report import to_jsonable
from qr.validation.stats import dsr

N_TRIALS = 72
SIGNAL_MIN = 15                      # 15:45 ET
DIAG_MIN = (30, 10, 5, 0)            # 15:30, 15:50, 15:55 y cierre (con look-ahead)
BPS = COST_BPS["equity_us"]
YAHOO = DATA_DIR / "raw" / "e035"
REPORTS = ROOT / "reports"
HYPOTHESIS = ("Los cierres cerca del mínimo del día reflejan presión vendedora de liquidez al final de la sesión; "
              "quien compra en la subasta cobra la reversión de las sesiones siguientes.")


def download_yahoo() -> None:
    from qr.data.sources import fetch_riskfree, fetch_yahoo
    YAHOO.mkdir(parents=True, exist_ok=True)
    end = str(HOLDOUT_START.date())
    fetch_yahoo(["QQQ"], start="1999-03-01", end=end).to_parquet(YAHOO / "qqq.parquet", index=False)
    fetch_riskfree(start="1999-03-01", end=end).to_frame().to_parquet(YAHOO / "rf.parquet")


def load() -> tuple[pd.DataFrame, pd.DataFrame, pd.Series]:
    bars = pd.read_parquet(DIR_5M / "QQQ_5m.parquet")
    px = pd.read_parquet(YAHOO / "qqq.parquet").set_index("date").sort_index()
    rf = pd.read_parquet(YAHOO / "rf.parquet").iloc[:, 0]
    return bars[bars.index < HOLDOUT_START.tz_localize("UTC")], px[px.index < HOLDOUT_START], rf[rf.index < HOLDOUT_START]


def clean(bars: pd.DataFrame, px: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """Regla de calidad del pre-registro: sesiones malas sin señal y año de inicio."""
    b = session_frame(bars)
    q = quality(b).reindex(px.index)
    q["ok"] = q["ok"].eq(True)
    q["gap"] = (q["bar_close"] / px["close"] - 1).abs()
    good = q["ok"] & (q["gap"] < 0.005)
    y = pd.DataFrame({"good": good.groupby(good.index.year).mean(),
                      "gap_med": q["gap"].groupby(q.index.year).median()})
    ok_year = (y["good"] >= 0.95) & (y["gap_med"] < 0.0005)
    bad = [int(k) for k in y.index[~ok_year]]
    first = max(bad) + 1 if bad else int(y.index[0])
    if first > 2023:
        raise ValueError(f"ningún año pasa el control de calidad:\n{y}")
    b = b[b["date"].isin(good.index[good])]
    info = {"first_year": first, "bad_sessions_used_period": int((~good[str(first):]).sum()),
            "sessions": int(len(good[str(first):])),
            "by_year": {int(k): {"good": float(v.good), "gap_med_bps": float(1e4 * v.gap_med)} for k, v in y.iterrows()}}
    return b, px[str(first):], info


def backtest(x: pd.Series, px: pd.DataFrame, rf: pd.Series, mult: float = 1.0, **kw) -> BacktestResult:
    p = px[["adj_close"]].rename(columns={"adj_close": "QQQ"})
    return run_backtest(p, targets(x, p.index, **kw), cost_bps=BPS * mult, rf_annual=rf, delay=0)


def buy_hold(px: pd.DataFrame, rf: pd.Series) -> BacktestResult:
    p = px[["adj_close"]].rename(columns={"adj_close": "QQQ"})
    t = pd.DataFrame(np.nan, index=p.index, columns=p.columns)
    t.iloc[0] = 1.0
    return run_backtest(p, t, cost_bps=BPS, rf_annual=rf, delay=0)


def trades(res: BacktestResult) -> pd.Series:
    """Retorno neto de cada operación, compuesto."""
    w = res.weights["QQQ"]
    held = w.shift(1).fillna(0.0) > 0
    tid = (held & ~held.shift(1, fill_value=False)).cumsum()
    g = (1 + res.gross[held]).groupby(tid[held]).prod() - 1
    first = pd.Series(held.index, held.index)[held].groupby(tid[held]).last()
    c = 2 * res.costs[res.costs > 0].median() if (res.costs > 0).any() else 0.0
    return pd.Series(g.to_numpy() - c, index=pd.DatetimeIndex(first))


def trade_stats(res: BacktestResult) -> dict:
    r = trades(res)
    pos, neg = r[r > 0].sum(), -r[r <= 0].sum()
    return {"n": len(r), "win_rate": float((r > 0).mean()), "pf": float(pos / neg), "avg": float(r.mean()),
            "top5_share": float(r.nlargest(5).sum() / r.sum())}


def alpha(res: BacktestResult, bench: BacktestResult, lags: int = 5) -> dict:
    """Alfa anual frente a B&H con t de Newey-West: separa timing de exposición media."""
    y = (res.returns - res.rf).to_numpy()
    X = np.column_stack([np.ones(len(y)), (bench.returns - bench.rf).to_numpy()])
    beta = np.linalg.lstsq(X, y, rcond=None)[0]
    u = X * (y - X @ beta)[:, None]
    S = u.T @ u
    for k in range(1, lags + 1):
        G = u[k:].T @ u[:-k]
        S += (1 - k / (lags + 1)) * (G + G.T)
    inv = np.linalg.inv(X.T @ X)
    V = inv @ S @ inv
    return {"alpha_annual": float(252 * beta[0]), "beta": float(beta[1]), "t_nw": float(beta[0] / np.sqrt(V[0, 0]))}


def sharpe(r: BacktestResult) -> float:
    return float(r.summary()["sharpe"])


def run(n_boot: int = 2000, out_name: str = "e035") -> dict:
    bars, px, rf = load()
    b, px, info = clean(bars, px)
    ibs = {m: ibs_at(b, m) for m in (SIGNAL_MIN, *DIAG_MIN)}
    main, bench = backtest(ibs[SIGNAL_MIN], px, rf), buy_hold(px, rf)
    prices = px[["adj_close"]].rename(columns={"adj_close": "QQQ"})
    rep = standard_report(ReportInput(
        "035", "IBS QQQ, señal 15:45 y MOC", HYPOTHESIS, main, bench, N_TRIALS, prices=prices,
        stress=backtest(ibs[SIGNAL_MIN], px, rf, 2.0), stress_mult=2.0, oos_start="2016-01-01",
        notes=["'OOS' es solo el tramo 2016-23: ya se vio con datos diarios en [019a], no está limpio.",
               f"Holdout desde {HOLDOUT_START.date()} sin abrir."]), REPORTS / out_name, n_boot)
    diag = {}
    for m, x in ibs.items():
        r = backtest(x, px, rf)
        same = pd.concat([x < 0.20, ibs[0] < 0.20], axis=1)[x.notna() & ibs[0].notna()]
        diag[f"-{m} min"] = {"sharpe": sharpe(r), "sharpe_2016_23": sharpe(r.slice("2016-01-01")),
                             "cagr": r.summary()["cagr"], "max_dd": r.summary()["max_dd"], **trade_stats(r),
                             "entradas_que_coinciden_con_cierre": float((same.iloc[:, 0] & same.iloc[:, 1]).sum() / same.iloc[:, 0].sum())}
    costs = {f"x{k}": {"sharpe": sharpe(r := backtest(ibs[SIGNAL_MIN], px, rf, k)), "pf": trade_stats(r)["pf"]} for k in (0, 1, 2, 3)}
    grid = {f"{e:.2f}/{s:.1f}": sharpe(backtest(ibs[SIGNAL_MIN], px, rf, entry=e, exit=s))
            for e in (0.15, 0.20, 0.25) for s in (0.4, 0.5, 0.6)}
    t = rep["tabla"]
    ex = main.returns - main.rf
    crit = {
        "DSR >= 0,95 (N=72)": rep["dsr"] >= 0.95,
        "IC95% dSharpe vs B&H > 0": rep["delta_sharpe"]["ci_low"] > 0,
        "PF > 1 con costes x2": costs["x2"]["pf"] > 1,
        "Sharpe > B&H antes de 2016 y en 2016-23": all(
            t[k]["estrategia"]["sharpe"] > t[k]["benchmark"]["sharpe"] for k in ("IS", "OOS")),
        "p desplazamiento < 0,05": rep["p_desplazamiento"] < 0.05,
    }
    out = {"data": info, "hash_5m": frame_hash(bars.rename_axis("date").reset_index().assign(ticker="QQQ")), "n_trials": N_TRIALS, "criteria": crit,
           "passes_stage1": all(crit.values()), "trades": trade_stats(main), "alpha": alpha(main, bench),
           "dsr_n_plus_diag": dsr(ex, N_TRIALS + len(DIAG_MIN) + len(grid) - 1),
           "signal_time": diag, "costs": costs, "grid_sharpe": grid, "report": rep}
    (REPORTS / f"{out_name}_ibs_moc.json").write_text(
        json.dumps(to_jsonable(out), indent=1, ensure_ascii=False, default=str), encoding="utf-8")
    return out
