"""Ejecuta una ficha de idea pre-registrada y la anota en el registro de pruebas."""
from __future__ import annotations

import datetime as dt
import json
import shutil
import subprocess
from pathlib import Path

import pandas as pd

from qr.backtest.checks import assert_no_lookahead
from qr.backtest.costs import cost_vector
from qr.backtest.engine import run_backtest
from qr.data import UNIVERSE, load_prices, load_rf
from qr.data.store import DATA_DIR, ROOT, frame_hash, load_long, load_ohlc
from qr.strategies.base import buy_and_hold, periodic_rebalance
from qr.validation import validate, walk_forward, walk_forward_backtest
from qr.validation.report import to_jsonable

from .idea import load_idea
from .ledger import Ledger
from .registry import Context, build


class NotPreregisteredError(RuntimeError):
    pass


def _git(root: Path, *args) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True)


def check_preregistered(path: Path, repo_root: Path) -> str:
    """La ficha debe estar commiteada y sin cambios. Devuelve el commit que la fija."""
    rel = str(Path(path).resolve().relative_to(Path(repo_root).resolve())).replace("\\", "/")
    if _git(repo_root, "ls-files", "--error-unmatch", rel).returncode != 0:
        raise NotPreregisteredError(f"{rel} no está en git: haz commit de la ficha ANTES de ejecutar")
    if _git(repo_root, "diff", "--quiet", "HEAD", "--", rel).returncode != 0:
        raise NotPreregisteredError(f"{rel} tiene cambios sin commitear: la ficha no puede tocarse tras pre-registrarla")
    return _git(repo_root, "log", "-n1", "--format=%h", "--", rel).stdout.strip()


def check_integrity(strategy: str, ctx: Context, configs: list[dict], prices: pd.DataFrame,
                    n_cuts: int = 60) -> None:
    """Puerta previa: si alguna configuración usa datos futuros, LookAheadError y no se calcula ningún resultado.

    Se corta también el contexto (OHLC, rf): una estrategia que lea el futuro por ahí no se detecta cortando solo
    los precios.
    """
    for p in configs:
        assert_no_lookahead(lambda px, p=p: build(strategy, ctx.until(px.index[-1]), p)(px), prices, n_cuts=n_cuts)


def _tickers(universe) -> list[str]:
    if universe == "etfs":
        return [t for t, c in UNIVERSE.items() if c != "crypto"]
    return list(universe)


def run_idea(path: str | Path, data_dir: Path = DATA_DIR, repo_root: Path = ROOT,
             experiments_dir: Path | None = None, ledger_path: Path | None = None,
             n_boot: int = 2000, verbose: bool = True) -> dict:
    path = Path(path)
    idea = load_idea(path)
    commit = check_preregistered(path, repo_root)
    experiments_dir = experiments_dir or repo_root / "experiments"
    ledger = Ledger(ledger_path or repo_root / "ideas" / "trials.csv")
    if (ledger.read()["idea_id"] == idea.id).any():
        print(f"Aviso: la idea {idea.id} ya se ejecutó; no suma a N, pero los resultados no deberían cambiar.")

    tickers = _tickers(idea.universe)
    rf = load_rf(data_dir)
    prices = load_prices(tickers, start=idea.start, data_dir=data_dir)
    ctx = Context(ohlc=load_ohlc(tickers, start=idea.start, data_dir=data_dir), extra={"rf_annual": rf})
    costs = cost_vector(tickers)
    n_global = max(ledger.n_global((idea.id, idea.n_configs)), idea.n_global or 0)
    configs = idea.configs()
    check_integrity(idea.strategy, ctx, configs, prices)

    if idea.walk_forward:
        folds = list(walk_forward(prices.index, **idea.walk_forward))
        wf = walk_forward_backtest(prices, lambda **p: build(idea.strategy, ctx, p), configs, folds,
                                   cost_bps=costs, rf_annual=rf)
        res, chosen = wf.oos, wf.folds["params"].astype(str).value_counts().to_dict()
    else:
        tg = build(idea.strategy, ctx, configs[0])(prices)
        start = tg.dropna(how="all").index[0]
        res, chosen = run_backtest(prices, tg, costs, rf).slice(start), {str(configs[0]): 1}

    if idea.eval_start:
        res = res.slice(idea.eval_start)
    s0 = res.returns.index[0]
    bstrat = buy_and_hold() if idea.benchmark == "buy_and_hold" else periodic_rebalance(freq="M")
    bench = run_backtest(prices, bstrat(prices), costs, rf).slice(s0)
    v = validate(res, bench, n_trials=n_global, n_boot=n_boot)
    v["benchmark_summary"] = bench.summary()
    v["params_chosen"] = chosen

    ts = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    run_id = f"{idea.id}-{ts}"
    out = Path(experiments_dir) / run_id
    out.mkdir(parents=True, exist_ok=True)
    shutil.copy(path, out / "idea.yaml")
    data_hash = frame_hash(load_long(data_dir))
    meta = {"run_id": run_id, "git_commit_idea": commit, "data_hash": data_hash, "n_global": n_global}
    (out / "metrics.json").write_text(json.dumps(to_jsonable({**meta, **v}), indent=2, default=str))
    pd.DataFrame({"strategy": res.returns, "benchmark": bench.returns, "rf": res.rf}).to_csv(out / "returns.csv")

    S, B, vb = v["summary"], v["benchmark_summary"], v["vs_benchmark"]
    ledger.append({"run_id": run_id, "idea_id": idea.id, "name": idea.name, "n_configs": idea.n_configs,
                   "timestamp": ts, "git_commit": commit, "data_hash": data_hash,
                   "oos_start": S["start"], "oos_end": S["end"], "sharpe": round(S["sharpe"], 3),
                   "bench_sharpe": round(B["sharpe"], 3), "dsharpe_lo": round(vb["ci_low"], 3),
                   "dsharpe_hi": round(vb["ci_high"], 3), "dsr": round(v["dsr"], 3), "n_global": n_global,
                   "max_dd": round(S["max_dd"], 3), "bench_dd": round(B["max_dd"], 3), "verdict": v["verdict"]})
    if verbose:
        print(f"[{idea.id}] {idea.name}  ({S['start']} -> {S['end']}, N global = {n_global})")
        print(f"  Sharpe {S['sharpe']:.2f} vs bench {B['sharpe']:.2f}  ΔSharpe {vb['diff']:+.2f} "
              f"IC95% [{vb['ci_low']:+.2f}, {vb['ci_high']:+.2f}]  DSR {v['dsr']:.2f}")
        print(f"  MaxDD {S['max_dd']:.0%} vs {B['max_dd']:.0%}  CAGR {S['cagr']:.1%} vs {B['cagr']:.1%}  "
              f"turnover {S['turnover_annual']:.1f}  coste/año {S['cost_drag_annual']:.2%}")
        print(f"  Params: {chosen}")
        print(f"  {v['verdict']}")
        print(f"  Predicción pre-registrada: {idea.prediction}")
        print(f"  -> {out}  (recuerda: git add ideas/trials.csv && git commit)")
    return {**meta, **v}
