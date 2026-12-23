"""[037] IBS con tendencia (037a), volatilidad objetivo (037b) y cartera 80/20 (037c).

Reglas, controles y criterios fijados en RESEARCH_LOG [037] antes de descargar datos. `run("ajuste")` no
puede ver 2016+: el fichero de ajuste se descarga cortado y `load` lo comprueba.
"""
from __future__ import annotations

import itertools
import json
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, replace

import numpy as np
import pandas as pd

from qr.backtest.engine import BacktestResult, rf_per_period
from qr.backtest.metrics import cagr, sharpe, summary
from qr.backtest.open_exec import run_backtest_open, simulate_open
from qr.data.store import DATA_DIR, ROOT, frame_hash
from qr.replication.data import bars_from_long
from qr.replication.trades import yearly_returns
from qr.strategies.base import buy_and_hold, periodic_rebalance
from qr.strategies.ibs_trend import above_sma, ibs_trend_spans, spans_to_targets
from qr.strategies.vol_target import vol_target_targets
from qr.validation.nulls import random_entry_targets
from qr.validation.report import to_jsonable, validate

DIR = DATA_DIR / "raw" / "e037"
REPORTS = ROOT / "reports"
ASSETS = ["SPY", "QQQ"]
FIT_END = pd.Timestamp("2015-12-31")
# último día descargado de cada periodo; "completa" solo para las candidatas que sobrevivan al tramo 1. Termina el
# 2026-12-21 porque el día de la descarga (23-dic) Yahoo no tenía la sesión del 22 y daba la del 23 a medias.
LAST_DAY = {"ajuste": FIT_END, "validacion_2016_2023": pd.Timestamp("2023-12-31"),
            "validacion_completa": pd.Timestamp("2026-12-21")}
N_TRIALS = 124
SPLIT = {"ajuste": "2001-01-01", "validacion_completa": "2024-01-01"}  # corte informativo dentro del periodo
COST, COST_X2 = 2.0, 4.0
N_SIMS = 1000
WEIGHT = 0.5
MIX = {"b": 0.8, "a": 0.2}
BASE_A = (0.20, 0.80)
GRID_A = list(itertools.product((0.15, 0.20, 0.25), (0.7, 0.8, 0.9)))
BASE_B = (0.12, 20)
GRID_B = list(itertools.product((0.10, 0.12, 0.15), (20, 40, 60)))
MIN_NEIGHBOURS = 5  # de 8


def download(period: str = "ajuste") -> dict:
    """Los tickers van de uno en uno: en paralelo, la caché de yfinance se bloquea y falta alguno."""
    from qr.data.sources import fetch_riskfree, fetch_yahoo
    last = LAST_DAY[period]
    name, end = period, str((last + pd.Timedelta(days=1)).date())
    DIR.mkdir(parents=True, exist_ok=True)
    px = pd.concat([fetch_yahoo([t], start="1993-01-01", end=end) for t in ASSETS], ignore_index=True)
    rf = fetch_riskfree(start="1993-01-01", end=end)
    px.to_parquet(DIR / f"{name}_px.parquet", index=False)
    rf.to_frame().to_parquet(DIR / f"{name}_rf.parquet")
    man = {"hash": frame_hash(px), "descargado": str(pd.Timestamp.now(tz="UTC").date()),
           "tickers": {t: [str(g["date"].min().date()), str(g["date"].max().date()), len(g)]
                       for t, g in px.groupby("ticker")}}
    (DIR / f"{name}_manifest.json").write_text(json.dumps(man, indent=2))
    return man


@dataclass
class Data:
    bars: dict[str, pd.DataFrame]  # OHLC ajustado, todos con el índice de SPY
    rf: pd.Series
    start: pd.Timestamp  # primer día evaluado
    end: pd.Timestamp

    def wide(self, f: str) -> pd.DataFrame:
        return pd.DataFrame({a: b[f] for a, b in self.bars.items()})

    @property
    def index(self) -> pd.DatetimeIndex:
        return self.bars["SPY"].index


def load(period: str = "ajuste") -> Data:
    long = pd.read_parquet(DIR / f"{period}_px.parquet")
    rf = pd.read_parquet(DIR / f"{period}_rf.parquet").iloc[:, 0]
    last = LAST_DAY[period]
    if long["date"].max() > last:
        raise RuntimeError(f"los datos de {period} contienen fechas posteriores a {last.date()}")
    ix = long.loc[long["ticker"] == "SPY", "date"].sort_values()
    bars = {}
    for a in ASSETS:
        b = bars_from_long(long, a)[["aopen", "ahigh", "alow", "aclose"]]
        bars[a] = b.set_axis(["open", "high", "low", "close"], axis=1).reindex(pd.DatetimeIndex(ix))
        inner = bars[a].loc[b.index[0]:]
        if inner.isna().any().any() or not b.index.isin(ix).all():
            raise RuntimeError(f"{a}: calendario distinto del de SPY")
    d = Data(bars, rf, FIT_END, pd.Timestamp(ix.iloc[-1]))
    if period == "ajuste":
        first = np.flatnonzero(bars["SPY"]["close"].rolling(200).mean().notna())[0]
        d.start = d.index[first + 1]
    else:
        d.start = d.index[d.index > FIT_END][0]
    return d


def backtest(d: Data, targets: pd.DataFrame, cost: float) -> BacktestResult:
    cols = list(targets.columns)
    return run_backtest_open(d.wide("open")[cols], d.wide("close")[cols], targets, cost, d.rf).slice(d.start, d.end)


# ---------- 037a ----------
def spans_a(d: Data, entry: float, exit: float) -> pd.DataFrame:
    """Operaciones con entrada dentro del periodo evaluado (y con apertura de entrada disponible)."""
    s = ibs_trend_spans(d.bars, entry, exit)
    first = d.index.get_loc(d.start)
    return s[(s["entry"] >= first) & (s["entry"] < len(d.index))].reset_index(drop=True)


def null_a(d: Data, spans: pd.DataFrame, costs: tuple[float, ...], n: int = N_SIMS, seed: int = 0) -> dict:
    """Entradas al azar con el mismo número de operaciones y duraciones por activo. Por coste: Sharpe, CAGR
    y serie media de las simulaciones."""
    T, first = len(d.index), d.index.get_loc(d.start)
    rng = np.random.default_rng(seed)
    tg = np.full((n, T, len(ASSETS)), np.nan)
    for j, a in enumerate(ASSETS):
        s = spans[spans["asset"] == a]
        dur = np.where(s["exit"] >= 0, s["exit"], T - 1) - s["entry"]
        ok = above_sma(d.bars[a]["close"]).to_numpy().copy()
        ok[: first - 1] = False
        tg[:, :, j] = random_entry_targets(ok, dur[dur > 0], n, WEIGHT, rng)
    rf = rf_per_period(d.index, d.rf)
    out = {}
    for c in costs:
        net = simulate_open(d.wide("open").to_numpy(), d.wide("close").to_numpy(), tg,
                            np.full(len(ASSETS), c), rf.to_numpy())["net"][:, first:]
        ex = net - rf.to_numpy()[first:]
        out[c] = {"sharpe": np.sqrt(252) * ex.mean(axis=1) / ex.std(axis=1, ddof=1),
                  "cagr": np.prod(1 + net, axis=1) ** (252 / net.shape[1]) - 1,
                  "mean": pd.Series(net.mean(axis=0), index=d.index[first:])}
    return out


def cell_a(d: Data, params: tuple[float, float]) -> dict:
    spans = spans_a(d, *params)
    tg = spans_to_targets(spans, d.index, ASSETS, WEIGHT)
    null = null_a(d, spans, (COST, COST_X2))
    row = {"entrada": params[0], "salida": params[1], "ops": len(spans)}
    for c, tag in ((COST, ""), (COST_X2, "_x2")):
        r = backtest(d, tg, c)
        s, g = sharpe(r.returns, rf=r.rf), cagr(r.returns)
        p95 = float(np.percentile(null[c]["sharpe"], 95))
        row |= {f"sharpe{tag}": s, f"control_p50{tag}": float(np.median(null[c]["sharpe"])),
                f"control_p95{tag}": p95, f"percentil{tag}": float(100 * np.mean(null[c]["sharpe"] < s)),
                f"percentil_cagr{tag}": float(100 * np.mean(null[c]["cagr"] < g)), f"gana{tag}": bool(s > p95)}
    return row


# ---------- 037b ----------
def control_b(d: Data, res: BacktestResult, cost: float) -> BacktestResult:
    w = float(res.weights.sum(axis=1).mean())
    return backtest(d, periodic_rebalance({"SPY": w})(d.wide("close")[["SPY"]]), cost)


def cell_b(d: Data, params: tuple[float, int]) -> dict:
    tg = vol_target_targets(d.bars["SPY"]["close"].rename("SPY"), *params)
    row = {"objetivo": params[0], "ventana": params[1]}
    for c, tag in ((COST, ""), (COST_X2, "_x2")):
        r = backtest(d, tg, c)
        k = control_b(d, r, c)
        s, q = sharpe(r.returns, rf=r.rf), sharpe(k.returns, rf=k.rf)
        row |= {f"sharpe{tag}": s, f"control{tag}": q, f"gana{tag}": bool(s > q)}
    row |= {"exposicion": float(r.weights.sum(axis=1).mean()), "ops": int((r.turnover > 0).sum())}
    return row


# ---------- 037c ----------
def monthly_mix(a: BacktestResult, b: BacktestResult, cost: float) -> BacktestResult:
    """Dos subcuentas que vuelven a 80/20 en el primer día de cada mes; mover dinero paga dos lados."""
    per = a.returns.index.to_period("M")
    va, vb, prev = MIX["a"], MIX["b"], per[0]
    rows, W = [], []
    for i, p in enumerate(per):
        c = 0.0
        if p != prev:
            tot = va + vb
            c = 2 * abs(va - MIX["a"] * tot) * cost / 1e4
            tot -= c
            va, vb, prev = MIX["a"] * tot, MIX["b"] * tot, p
        before = va + vb + c
        va, vb = va * (1 + a.returns.iloc[i]), vb * (1 + b.returns.iloc[i])
        rows.append((va + vb) / before - 1)
        W.append(va / (va + vb))
    wa = pd.Series(W, index=a.returns.index)
    w = a.weights.mul(wa, axis=0).add(b.weights.mul(1 - wa, axis=0), fill_value=0.0)
    r = pd.Series(rows, index=wa.index)
    cost_s = a.costs * wa + b.costs * (1 - wa)
    return BacktestResult(r, r + cost_s, cost_s, a.turnover * wa + b.turnover * (1 - wa), w, a.rf)


# ---------- informe ----------
def metrics(r: BacktestResult, ops: int | None) -> dict:
    s = summary(r.returns, rf=r.rf)
    return {k: s[k] for k in ("cagr", "vol", "sharpe", "max_dd", "max_dd_days")} | {
        "exposicion": float(r.weights.sum(axis=1).mean()), "exposicion_max": float(r.weights.sum(axis=1).max()),
        "ops": ops, "coste_anual": float(r.costs.sum() / (len(r.returns) / 252))}


def trade_table(d: Data, spans: pd.DataFrame, entry: float = 0.2) -> pd.DataFrame:
    """Operaciones legibles con todo lo necesario para comprobarlas a mano."""
    from qr.strategies.ibs import ibs
    x = {a: ibs(b) for a, b in d.bars.items()}
    sma = {a: b["close"].rolling(200).mean() for a, b in d.bars.items()}
    rows = []
    for s in spans[spans["exit"].between(0, len(d.index) - 1)].itertuples(index=False):
        b, ix = d.bars[s.asset], d.index
        pe, px = b["open"].iloc[s.entry], b["open"].iloc[s.exit]
        rows.append({"activo": s.asset, "señal": ix[s.signal].date(), "ibs_señal": x[s.asset].iloc[s.signal],
                     "cierre_señal": b["close"].iloc[s.signal], "sma200": sma[s.asset].iloc[s.signal],
                     "entrada": ix[s.entry].date(), "px_entrada": pe, "señal_salida": ix[s.exit_signal].date(),
                     "ibs_salida": x[s.asset].iloc[s.exit_signal], "salida": ix[s.exit].date(), "px_salida": px,
                     "sesiones": s.exit - s.entry, "motivo": s.reason,
                     "ret_neto": px / pe * (1 - COST / 1e4) ** 2 - 1})
    return pd.DataFrame(rows)


def _cell(job):
    kind, d, p = job
    return (cell_a if kind == "a" else cell_b)(d, p)


def neighbours_ok(grid: list[dict], base: tuple, keys: tuple[str, str]) -> int:
    return sum(g["gana"] for g in grid if (g[keys[0]], g[keys[1]]) != base)


def split_diagnostic(d: Data, cut: str) -> list[dict]:
    """Candidatas base a cada lado de `cut`. Informativo: no entra en los criterios."""
    before = d.index[d.index < cut][-1]
    early = replace(d, bars={a: b.loc[:before] for a, b in d.bars.items()}, end=before)
    late = replace(d, start=d.index[d.index >= cut][0])
    rows = []
    for x in (early, late):
        a, b = cell_a(x, BASE_A), cell_b(x, BASE_B)
        rows.append({"desde": str(x.start.date()), "hasta": str(x.end.date()), "sharpe_a": a["sharpe"],
                     "p95_a": a["control_p95"], "percentil_a": a["percentil"], "ops_a": a["ops"],
                     "sharpe_b": b["sharpe"], "control_b": b["control"],
                     "sharpe_spy": sharpe((r := backtest(x, buy_and_hold()(x.wide("close")[["SPY"]]), COST)).returns, rf=r.rf)})
    return rows


def run(period: str = "ajuste", save: bool = True) -> dict:
    d = load(period)
    with ProcessPoolExecutor() as ex:
        cells = list(ex.map(_cell, [("a", d, p) for p in GRID_A] + [("b", d, p) for p in GRID_B]))
    ga, gb = cells[:9], cells[9:]
    base_a = next(g for g in ga if (g["entrada"], g["salida"]) == BASE_A)
    base_b = next(g for g in gb if (g["objetivo"], g["ventana"]) == BASE_B)

    spans = spans_a(d, *BASE_A)
    ta = spans_to_targets(spans, d.index, ASSETS, WEIGHT)
    tb = vol_target_targets(d.bars["SPY"]["close"].rename("SPY"), *BASE_B)
    null = null_a(d, spans, (COST, COST_X2))
    spy = d.wide("close")[["SPY"]]
    res, table = {}, {}
    for c in (COST, COST_X2):
        a, b = backtest(d, ta, c), backtest(d, tb, c)
        k, bh, m = control_b(d, b, c), backtest(d, buy_and_hold()(spy), c), monthly_mix(a, b, c)
        res[c] = {"037a": a, "037b": b, "037c": m, "control_b": k, "bh_spy": bh}
        na, nb = len(spans), int((b.turnover > 0).sum())
        ops = {"037a": na, "037b": nb, "037c": na + nb, "control_b": int((k.turnover > 0).sum()), "bh_spy": 1}
        table[f"{c:g}pb"] = {n: metrics(r, ops[n]) for n, r in res[c].items()}
    R = res[COST]
    mean_null = BacktestResult(null[COST]["mean"], null[COST]["mean"], R["037a"].costs, R["037a"].turnover,
                               R["037a"].weights, R["037a"].rf)
    inf = {}
    for n, bench in (("037a", mean_null), ("037b", R["control_b"]), ("037c", R["bh_spy"])):
        v, s = validate(R[n], bench, N_TRIALS), validate(R[n], R["bh_spy"], N_TRIALS)
        inf[n] = {"dsr": v["dsr"], "ic_sharpe": v["bootstrap_sharpe"], "delta_control": v["vs_benchmark"],
                  "delta_spy": s["vs_benchmark"]}
    na, nb = neighbours_ok(ga, BASE_A, ("entrada", "salida")), neighbours_ok(gb, BASE_B, ("objetivo", "ventana"))
    crit = {"037a": {"control": base_a["gana"], "costes_x2": base_a["gana_x2"], "vecinos": na,
                     "sobrevive": bool(base_a["gana"] and base_a["gana_x2"] and na >= MIN_NEIGHBOURS)},
            "037b": {"control": base_b["gana"], "costes_x2": base_b["gana_x2"], "vecinos": nb,
                     "sobrevive": bool(base_b["gana"] and base_b["gana_x2"] and nb >= MIN_NEIGHBOURS)}}
    rets = pd.DataFrame({n: r.returns for n, r in R.items()})
    trades = trade_table(d, spans)
    out = {"periodo": period, "desde": str(d.start.date()), "hasta": str(d.end.date()), "n_trials": N_TRIALS,
           "manifest": json.loads((DIR / f"{period}_manifest.json").read_text()),
           "tabla": table, "criterios": crit, "inferencia": inf, "parrilla_a": ga, "parrilla_b": gb,
           "correlacion": rets.corr().to_dict(),
           "correlacion_mensual": ((1 + rets).groupby(rets.index.to_period("M")).prod() - 1).corr().to_dict(),
           "por_ano": {n: {int(y): v for y, v in yearly_returns(rets[n]).items()} for n in rets},
           "ops_a": {"por_activo": spans["asset"].value_counts().to_dict(),
                     "motivo": spans["reason"].value_counts().to_dict(),
                     "sesiones_media": float(trades["sesiones"].mean()),
                     "acierto": float((trades["ret_neto"] > 0).mean()),
                     "ret_medio": float(trades["ret_neto"].mean())}}
    if period in SPLIT:
        out["mitades"] = split_diagnostic(d, SPLIT[period])
    if save:
        stem = REPORTS / f"e037_{period}"
        stem.with_suffix(".json").write_text(json.dumps(to_jsonable(out), indent=1, default=float))
        trades.to_csv(f"{stem}_operaciones.csv", index=False, float_format="%.6f")
        rets.to_csv(f"{stem}_retornos.csv", float_format="%.8f")
    return out | {"_d": d, "_res": res, "_null": null, "_spans": spans, "_trades": trades}
