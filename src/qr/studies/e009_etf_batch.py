"""[009]-[012] Tanda de ETFs: ejecuta las fichas y añade la puerta a paper y los diagnósticos.

Los diagnósticos (subperiodos, costes, nula) están fijados en el pre-registro y no cambian el veredicto.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from qr.backtest.costs import cost_vector
from qr.backtest.engine import BacktestResult, run_backtest
from qr.backtest.metrics import sharpe
from qr.data import load_prices, load_rf
from qr.data.store import DATA_DIR, ROOT, load_ohlc
from qr.factory.idea import load_idea
from qr.factory.registry import Context, build
from qr.factory.runner import run_idea
from qr.strategies.base import buy_and_hold, periodic_rebalance
from qr.validation import walk_forward, walk_forward_backtest
from qr.validation.bootstrap import bootstrap_max_dd_diff
from qr.validation.report import to_jsonable

CARDS = ["009_turn_of_month", "010_dual_momentum", "011_sector_momentum", "012_rsi_bollinger"]
STRESS = 3.0


def monthly_cvar(r: pd.Series, q: float = 0.05) -> float:
    """Pérdida media en el 5% de peores meses (positiva = pérdida)."""
    m = (1 + r).groupby(r.index.to_period("M")).prod() - 1
    k = max(1, int(np.ceil(q * len(m))))
    return float(-m.nsmallest(k).mean())


def shifted_null(res: BacktestResult, prices: pd.DataFrame, n: int = 2000, seed: int = 0) -> float:
    """p-valor frente a la misma secuencia de posiciones (y costes) desplazada en el tiempo al azar.

    Conserva exposición, duración y rotación; solo rompe la relación entre señal y retorno.
    """
    ix = res.returns.index
    ex = prices.pct_change().reindex(ix).sub(res.rf, axis=0).to_numpy()
    w = res.weights.shift(1).fillna(0.0).to_numpy()
    c = res.costs.to_numpy()

    def s(k: int) -> float:
        x = (np.roll(w, k, axis=0) * ex).sum(axis=1) - np.roll(c, k)
        return float(x.mean() / x.std(ddof=1))

    obs = s(0)
    ks = np.random.default_rng(seed).integers(21, len(ix) - 21, n)
    return float((1 + sum(s(int(k)) >= obs for k in ks)) / (1 + n))


def backtests(idea, mult: float = 1.0, data_dir: Path = DATA_DIR):
    """(estrategia, benchmark, precios) de toda la historia disponible con costes × mult."""
    px, rf = load_prices(idea.universe, data_dir=data_dir), load_rf(data_dir)
    ctx = Context(ohlc=load_ohlc(idea.universe, data_dir=data_dir), extra={"rf_annual": rf})
    costs = cost_vector(idea.universe, mult)
    if idea.walk_forward:
        res = walk_forward_backtest(px, lambda **p: build(idea.strategy, ctx, p), idea.configs(),
                                    list(walk_forward(px.index, **idea.walk_forward)), costs, rf).oos
    else:
        tg = build(idea.strategy, ctx, idea.configs()[0])(px)
        res = run_backtest(px, tg, costs, rf).slice(tg.dropna(how="all").index[0])
    b = buy_and_hold() if idea.benchmark == "buy_and_hold" else periodic_rebalance(freq="M")
    return res, run_backtest(px, b(px), costs, rf).slice(res.returns.index[0]), px


def _pair(s: BacktestResult, b: BacktestResult) -> dict:
    S, B = s.summary(), b.summary()
    return {"desde": S["start"], "hasta": S["end"], "sharpe": S["sharpe"], "bench": B["sharpe"],
            "max_dd": S["max_dd"], "bench_dd": B["max_dd"], "cagr": S["cagr"], "bench_cagr": B["cagr"],
            "exposicion": S["net_exposure"], "rotacion": S["turnover_annual"], "coste": S["cost_drag_annual"]}


def analyse(card: str, n_boot: int = 2000) -> dict:
    path = ROOT / "ideas" / f"{card}.yaml"
    idea = load_idea(path)
    main = run_idea(path, n_boot=n_boot)
    s, b, px = backtests(idea)
    s3, b3, _ = backtests(idea, STRESS)
    ev = idea.eval_start or s.returns.index[0]
    out = {"main": main, "historia_completa": _pair(s, b), "evaluacion": _pair(s.slice(ev), b.slice(ev))}
    if idea.eval_start:
        before = pd.Timestamp(idea.eval_start) - pd.Timedelta(days=1)
        out["antes_publicacion"] = _pair(s.slice(None, before), b.slice(None, before))
    s, b, s3, b3 = (x.slice(ev) for x in (s, b, s3, b3))
    st = _pair(s3, b3)
    out["estres"] = st
    out["cvar"] = {"estrategia": monthly_cvar(s3.returns), "bench": monthly_cvar(b3.returns)}
    out["puerta"] = {"dsharpe>=0": st["sharpe"] >= st["bench"],
                     "maxdd<=0.8x": abs(st["max_dd"]) <= 0.8 * abs(st["bench_dd"]),
                     "cvar<=bench": out["cvar"]["estrategia"] <= out["cvar"]["bench"]}
    out["pasa_puerta"] = all(out["puerta"].values())
    out["p_desplazamiento"] = shifted_null(s, px)
    out["dd_diff"] = bootstrap_max_dd_diff(s.returns, b.returns, n_boot)
    if len(idea.universe) > 1 and "SPY" in idea.universe:
        spy = load_prices(["SPY"])["SPY"].pct_change().reindex(s.returns.index)
        out["spy_sharpe"] = sharpe(spy, rf=s.rf)
    return out


def run(reports_dir: Path = ROOT / "reports") -> int:
    res = {c: analyse(c) for c in CARDS}
    reports_dir.mkdir(exist_ok=True)
    (reports_dir / "e009_etf_batch.json").write_text(
        json.dumps(to_jsonable(res), indent=2, default=str, ensure_ascii=False), encoding="utf-8")
    rows = []
    for c, v in res.items():
        e, m = v["evaluacion"], v["main"]
        rows.append({"ficha": c, **e, "dS_lo": m["vs_benchmark"]["ci_low"], "dS_hi": m["vs_benchmark"]["ci_high"],
                     "dsr": m["dsr"], "p_desplaz": v["p_desplazamiento"], "estres_sharpe": v["estres"]["sharpe"],
                     "cvar": v["cvar"]["estrategia"], "bench_cvar": v["cvar"]["bench"],
                     "alpha": m["verdict"].split(":")[0], "puerta": "PASA" if v["pasa_puerta"] else "NO PASA"})
    t = pd.DataFrame(rows).set_index("ficha")
    t.to_csv(reports_dir / "e009_etf_batch.csv")
    with pd.option_context("display.float_format", "{:.3f}".format, "display.width", 200):
        print(t.T.to_string())
    for c, v in res.items():
        print(c, "\n  completa", v["historia_completa"], "\n  antes", v.get("antes_publicacion"),
              "\n  puerta", v["puerta"], "\n  estrés", v["estres"], "\n  SPY", v.get("spy_sharpe"),
              "\n  params", v["main"]["params_chosen"], "\n  ΔDD", v["dd_diff"])
    return 0
