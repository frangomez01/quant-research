"""[014] Rama agresiva: asimetría positiva y CAGR a igual drawdown que SPY (RESEARCH_LOG [014]).

Todo en retornos diarios netos de costes. La métrica principal (CAGR@DD) apalanca cada estrategia
hasta que su MaxDD iguala el de SPY buy & hold en el mismo periodo y compara la CAGR resultante.
L* se elige con el periodo entero: es una medida de riesgo comparable, no una regla operable.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats as st

from qr.backtest.costs import cost_vector
from qr.backtest.engine import BacktestResult, rf_per_period, run_backtest
from qr.data import load_prices, load_rf
from qr.data.cboe import load_cboe
from qr.data.store import DATA_DIR, ROOT
from qr.data.universe import UNIVERSE
from qr.strategies.portfolio import defensive_portfolio
from qr.studies import e007_options_proxy as e7
from qr.validation.bootstrap import stationary_indices
from qr.validation.report import to_jsonable
from qr.validation.stats import dsr

N_TRIALS = 33
FIN_SPREAD = 0.015        # financiación sobre lo prestado, anual
BORROW_FEE = 0.005        # préstamo de títulos en cortos, anual
RELEV_BPS = 3.0           # coste de rehacer el apalancamiento cada día
L_MAX = 3.0
REPORTS_DIR = ROOT / "reports"
ETFS = [t for t, c in UNIVERSE.items() if c != "crypto"]


# ---------------------------------------------------------------- estrategias
def tsmom_ls(lookback_months: int = 12, vol_lookback: int = 60, target_vol: float = 0.10,
             max_gross: float = 3.0, periods: int = 252):
    """Largo/corto por signo del retorno a 12 meses, peso ∝ 1/vol, cartera escalada a target_vol."""
    lb = 21 * lookback_months

    def f(prices: pd.DataFrame) -> pd.DataFrame:
        rets = prices.pct_change()
        mom = prices / prices.shift(lb) - 1
        per = prices.index.to_period("M")
        first = np.r_[True, per[1:] != per[:-1]]
        out = pd.DataFrame(np.nan, index=prices.index, columns=prices.columns)
        for i in np.flatnonzero(first):
            if i < max(lb, vol_lookback) or mom.iloc[i].isna().any():
                continue
            window = rets.iloc[i - vol_lookback + 1: i + 1]
            iv = 1.0 / (window.std().to_numpy() * np.sqrt(periods))
            w = np.sign(mom.iloc[i].to_numpy()) * iv / iv.sum()
            vol = float(np.sqrt(w @ (window.cov().to_numpy() * periods) @ w))
            scale = target_vol / vol if vol > 0 else 0.0
            w = w * scale
            g = np.abs(w).sum()
            if g > max_gross:
                w = w * max_gross / g
            out.iloc[i] = w
        return out
    return f


def financing_drag(weights: pd.DataFrame, index: pd.DatetimeIndex) -> pd.Series:
    """Diferencial de financiación de longs por encima del capital + préstamo de cortos (fracción diaria)."""
    w = weights.reindex(index)
    dt = index.to_series().diff().dt.days.fillna(1).to_numpy() / 365.0
    w_prev = w.shift(1).fillna(0.0)  # posición vigente durante el periodo
    long_excess = (w_prev.clip(lower=0).sum(axis=1) - 1).clip(lower=0)
    short = (-w_prev.clip(upper=0)).sum(axis=1)
    return (long_excess * FIN_SPREAD + short * BORROW_FEE) * dt


def trade_stats(res: BacktestResult, prices: pd.DataFrame) -> dict:
    """Operación = racha de signo constante de un activo. P&L = suma de contribuciones en exceso de rf."""
    ex = prices.pct_change().reindex(res.returns.index).sub(res.rf, axis=0)
    w = res.weights.shift(1).fillna(0.0)
    contrib = w * ex
    pnl = []
    for c in prices.columns:
        sgn = np.sign(w[c]).to_numpy()
        run_id = np.r_[0, np.cumsum(sgn[1:] != sgn[:-1])]
        g = contrib[c].groupby(run_id).sum()
        s = pd.Series(sgn).groupby(run_id).first()
        pnl.extend(g[s.to_numpy() != 0].tolist())
    p = np.array(pnl)
    win, loss = p[p > 0], p[p < 0]
    return {"n": int(len(p)), "acierto": float(len(win) / len(p)),
            "ganancia_media": float(win.mean()), "perdida_media": float(loss.mean()),
            "ratio_ganancia_perdida": float(win.mean() / -loss.mean()),
            "esperanza_por_operacion": float(p.mean())}


def monthly_blend(rets: pd.DataFrame, weights: dict[str, float]) -> pd.Series:
    """Cartera de mangas rebalanceada el primer día de cada mes; deriva dentro del mes."""
    rets = rets.dropna()
    w0 = np.array([weights[c] for c in rets.columns])
    per = rets.index.to_period("M")
    out = np.empty(len(rets))
    w = w0.copy()
    for i, (r, p) in enumerate(zip(rets.to_numpy(), per)):
        if i == 0 or p != per[i - 1]:
            w = w0.copy()
        g = float(w @ r)
        out[i] = g
        w = w * (1 + r) / (1 + g)
    return pd.Series(out, index=rets.index)


# ---------------------------------------------------------------- apalancamiento
def lever(r: np.ndarray, rf: np.ndarray, L, spread_d: np.ndarray) -> np.ndarray:
    """r_L = L·r − (L−1)·(rf + spread) − coste de rehacer L. L escalar o vector columna."""
    L = np.asarray(L, dtype=float)
    fund = (L - 1) * (rf + spread_d)
    relev = L * np.abs(L - 1) * np.abs(r - rf) * RELEV_BPS / 1e4
    return L * r - fund - relev


def max_dd(r: np.ndarray) -> np.ndarray:
    """MaxDD por fila (valor negativo)."""
    eq = np.cumprod(1 + np.atleast_2d(r), axis=-1)
    peak = np.maximum.accumulate(np.maximum(eq, 1.0), axis=-1)
    return (eq / peak - 1).min(axis=-1)


def cagr_rows(r: np.ndarray, periods: int = 252) -> np.ndarray:
    r = np.atleast_2d(r)
    return np.exp(np.log1p(r).sum(axis=-1) * periods / r.shape[-1]) - 1


def solve_L(r: np.ndarray, rf: np.ndarray, spread_d: np.ndarray, target_dd: np.ndarray, iters: int = 30) -> np.ndarray:
    """L* ∈ [0, L_MAX] por fila con MaxDD(r_L) = target_dd (bisección; MaxDD crece con L)."""
    r, rf, spread_d = np.atleast_2d(r), np.atleast_2d(rf), np.atleast_2d(spread_d)
    n = r.shape[0]
    lo, hi = np.zeros(n), np.full(n, L_MAX)
    at_max = max_dd(lever(r, rf, hi[:, None], spread_d)) >= target_dd
    for _ in range(iters):
        mid = (lo + hi) / 2
        dd = max_dd(lever(r, rf, mid[:, None], spread_d))
        deeper = dd < target_dd
        hi = np.where(deeper, mid, hi)
        lo = np.where(deeper, lo, mid)
    return np.where(at_max, L_MAX, (lo + hi) / 2)


def monthly(r: pd.Series) -> pd.Series:
    return (1 + r).groupby(r.index.to_period("M")).prod() - 1


def evaluate(name: str, r: pd.Series, spy: pd.Series, rf_d: pd.Series, n_boot: int = 1000,
             seed: int = 0, extra: dict | None = None, chunk: int = 250) -> dict:
    ix = r.dropna().index.intersection(spy.dropna().index)
    r, b, rf = r.loc[ix], spy.loc[ix], rf_d.reindex(ix).fillna(0.0)
    dt = ix.to_series().diff().dt.days.fillna(1).to_numpy() / 365.0
    spread_d = FIN_SPREAD * dt
    rv, bv, rfv = r.to_numpy(), b.to_numpy(), rf.to_numpy()

    dd_b = float(max_dd(bv)[0])
    L = float(solve_L(rv, rfv, spread_d, np.array([dd_b]))[0])
    rl = pd.Series(lever(rv, rfv, L, spread_d), index=ix)
    cagr_l, cagr_b = float(cagr_rows(rl.to_numpy())[0]), float(cagr_rows(bv)[0])

    idx = stationary_indices(len(ix), n_boot, 20.0, seed)
    Lb, d = np.empty(n_boot), np.empty(n_boot)
    for c in range(0, n_boot, chunk):  # por trozos: con 70 años de datos diarios no cabe todo en memoria
        sl = slice(c, c + chunk)
        R, B, RF, SP = rv[idx[sl]], bv[idx[sl]], rfv[idx[sl]], spread_d[idx[sl]]
        Lb[sl] = solve_L(R, RF, SP, max_dd(B))
        d[sl] = cagr_rows(lever(R, RF, Lb[sl][:, None], SP)) - cagr_rows(B)

    m, mb = monthly(rl), monthly(b)
    mrf = monthly(rf)
    ex_m = m - mrf
    sk, skb = float(st.skew(m, bias=False)), float(st.skew(mb, bias=False))
    exc = r - rf
    out = {
        "id": name, "desde": str(ix[0].date()), "hasta": str(ix[-1].date()), "anios": len(ix) / 252,
        "sharpe": float(np.sqrt(252) * exc.mean() / exc.std()),
        "sharpe_spy": float(np.sqrt(252) * (b - rf).mean() / (b - rf).std()),
        "dsr": float(dsr(exc, N_TRIALS)),
        "cagr_1x": float(cagr_rows(rv)[0]), "maxdd_1x": float(max_dd(rv)[0]),
        "vol_1x": float(r.std() * np.sqrt(252)),
        "L_star": L, "L_tope": L >= L_MAX - 1e-6, "reg_t": L <= 2.0,
        "cagr_L": cagr_l, "maxdd_L": float(max_dd(rl.to_numpy())[0]), "cagr_spy": cagr_b, "maxdd_spy": dd_b,
        "dcagr": cagr_l - cagr_b, "dcagr_ci": [float(np.quantile(d, 0.025)), float(np.quantile(d, 0.975))],
        "p_dcagr_le0": float((d <= 0).mean()),
        "skew_m": sk, "skew_m_spy": skb,
        "exceso_mensual_medio_L": float(ex_m.mean()),
        "t_exceso_mensual": float(ex_m.mean() / (ex_m.std() / np.sqrt(len(ex_m)))),
        "peor_mes_L": float(m.min()), "peor_mes_spy": float(mb.min()),
        "L_boot_p5_p95": [float(np.quantile(Lb, 0.05)), float(np.quantile(Lb, 0.95))],
    }
    out["criterios"] = {"ic_dcagr>0": out["dcagr_ci"][0] > 0, "skew>spy": sk > skb,
                        "esperanza>0": out["exceso_mensual_medio_L"] > 0}
    out["pasa"] = all(out["criterios"].values())
    out["equity_L"] = (1 + rl).cumprod()
    if extra:
        out.update(extra)
    return out


# ---------------------------------------------------------------- ejecución
def build_series(data_dir: Path = DATA_DIR) -> tuple[dict[str, pd.Series], pd.Series, pd.Series, dict]:
    rf_ann = load_rf(data_dir)
    spy_px = load_prices(["SPY"], data_dir=data_dir)["SPY"]
    spy = spy_px.pct_change().iloc[1:]
    rf_d = rf_per_period(spy_px.index, rf_ann).iloc[1:]
    series, extra = {}, {}

    # 014a trend L/S
    px = load_prices(ETFS, data_dir=data_dir)
    tg = tsmom_ls()(px)
    start = tg.dropna(how="all").index[0]
    res = run_backtest(px, tg, cost_vector(ETFS), rf_ann).slice(start)
    trend = res.returns - financing_drag(res.weights, res.returns.index)
    series["014a"] = trend
    extra["014a"] = {"operaciones": trade_stats(res, px), "bruto_medio": float(res.weights.abs().sum(axis=1).mean()),
                     "neto_medio": float(res.weights.sum(axis=1).mean()),
                     "coste_anual": float(res.costs.sum() / (len(res.returns) / 252))}

    # 007: mangas de opciones con costes de estrés, como en [007]
    levels = load_cboe(e7.CBOE_SYMBOLS, data_dir)
    for c in [c for c in levels if c != "VIX"]:
        clean, _ = e7.clean_level(levels[c], spy_px, c)
        levels = levels.drop(columns=c).join(clean.rename(c), how="outer")
    opt = {}
    for spec in e7.SPECS:
        if spec.id not in ("007a", "007d", "007e"):
            continue
        level = levels[spec.index].dropna()
        signal = None
        if spec.vrp_filter:
            signal = e7.vrp_signal(levels["VIX"].dropna(), spy_px, e7.roll_dates(level.index))
            level = level.loc[signal.index.min():]
        level = level.loc[max(level.index[0], spy_px.index[0]):]
        opt[spec.id] = e7.strategy_daily(level, rf_ann, spec, e7.COST_BPS["estres"], signal).returns

    # 014b, 014c combinaciones con rebalanceo mensual
    series["014b"] = monthly_blend(pd.DataFrame({"SPY": spy, "T": trend}), {"SPY": 0.5, "T": 0.5})
    series["014c"] = monthly_blend(pd.DataFrame({"SPY": spy, "PUT": opt["007a"], "T": trend}),
                                   {"SPY": 1 / 3, "PUT": 1 / 3, "T": 1 / 3})

    # 014d SPY > SMA200, si no T-bills
    spy_df = spy_px.to_frame()
    sma = spy_df.rolling(200).mean()
    tgd = (spy_df > sma).astype(float).where(sma.notna())
    rd = run_backtest(spy_df, tgd, cost_vector(["SPY"]), rf_ann)
    series["014d"] = rd.returns.loc["1994-01-01":]
    extra["014d"] = {"exposicion": float(rd.weights.loc["1994-01-01":].mean().iloc[0]),
                     "cambios_por_anio": float((rd.turnover.loc["1994-01-01":] > 0).sum() / 30)}

    # 014e-h reevaluaciones
    etf_rf = load_rf(data_dir)
    tg5 = defensive_portfolio()(px)
    s5 = tg5.dropna(how="all").index[0]
    series["014e (005 defensiva)"] = run_backtest(px, tg5, cost_vector(ETFS), etf_rf).slice(s5).returns
    series["014f (007a put)"] = opt["007a"]
    series["014g (007d collar)"] = opt["007d"]
    series["014h (007e put+VRP)"] = opt["007e"]
    return series, spy, rf_d, extra


def run(data_dir: Path = DATA_DIR, reports_dir: Path = REPORTS_DIR, n_boot: int = 1000) -> int:
    series, spy, rf_d, extra = build_series(data_dir)
    results = {k: evaluate(k, v, spy, rf_d, n_boot, extra=extra.get(k)) for k, v in series.items()}
    equities = pd.DataFrame({k: v.pop("equity_L") for k, v in results.items()})
    reports_dir.mkdir(parents=True, exist_ok=True)
    equities.to_csv(reports_dir / "e014_aggressive_equity.csv")
    (reports_dir / "e014_aggressive.json").write_text(
        json.dumps(to_jsonable(results), indent=2, default=str, ensure_ascii=False), encoding="utf-8")
    cols = ["desde", "sharpe", "sharpe_spy", "dsr", "maxdd_1x", "L_star", "cagr_L", "cagr_spy", "dcagr",
            "dcagr_ci", "maxdd_spy", "skew_m", "skew_m_spy", "exceso_mensual_medio_L", "pasa"]
    t = pd.DataFrame(results).T[cols]
    t.to_csv(reports_dir / "e014_aggressive.csv")
    with pd.option_context("display.width", 250, "display.max_columns", 30):
        print(t.to_string())
    for k in ("014a", "014d"):
        print(k, {kk: vv for kk, vv in results[k].items() if kk in ("operaciones", "bruto_medio", "neto_medio",
                                                                      "coste_anual", "exposicion", "cambios_por_anio",
                                                                      "L_boot_p5_p95", "peor_mes_L", "peor_mes_spy")})
    return 0
