"""Informe de validación de una estrategia: todo lo que hay que mirar antes de creerse un Sharpe."""
from __future__ import annotations

import numpy as np
import pandas as pd

from qr.backtest.engine import BacktestResult

from .bootstrap import bootstrap_max_dd, bootstrap_sharpe, bootstrap_sharpe_diff
from .stats import annualize, dsr, min_track_record, psr


def last_third_sharpe(excess: pd.Series, periods: int = 252) -> float:
    """Sharpe anualizado del último tercio de las observaciones. NaN si no hay variación (p. ej. siempre en caja)."""
    x = excess.dropna().iloc[-(len(excess.dropna()) // 3):]
    sd = float(x.std(ddof=1))
    return annualize(float(x.mean()) / sd, periods) if sd > 1e-12 else float("nan")


def validate(res: BacktestResult, bench: BacktestResult | None = None, n_trials: int = 1,
             var_trials: float | None = None, n_boot: int = 2000, seed: int = 0) -> dict:
    ex = (res.returns - res.rf.reindex(res.returns.index).fillna(0.0)).dropna()
    P = res.periods
    out = {
        "summary": res.summary(),
        "n_trials": n_trials,
        "psr_vs_0": psr(ex),
        "dsr": dsr(ex, n_trials, var_trials),
        "min_track_record_years": min_track_record(ex) / P,
        "last_third_sharpe": last_third_sharpe(ex, P),
        "bootstrap_sharpe": bootstrap_sharpe(ex, n_boot, periods=P, seed=seed),
        "bootstrap_max_dd": bootstrap_max_dd(res.returns, n_boot, seed=seed),
    }
    if bench is not None:
        bex = (bench.returns - bench.rf.reindex(bench.returns.index).fillna(0.0)).dropna()
        out["vs_benchmark"] = bootstrap_sharpe_diff(ex, bex, n_boot, periods=P, seed=seed)
        out["benchmark_sharpe"] = annualize(float(bex.mean() / bex.std(ddof=1)), P)
    out["verdict"] = verdict(out)
    return out


def verdict(v: dict) -> str:
    """Criterio del proyecto: DSR >= 0.95, Sharpe > 0 en el último tercio y, si hay benchmark, IC de la diferencia > 0.

    El último tercio es obligatorio desde 2026-12-25 ([041]); los veredictos anteriores no se recalculan.
    """
    reasons = []
    if not v["dsr"] >= 0.95:
        reasons.append(f"DSR {v['dsr']:.2f} < 0.95 con N={v['n_trials']}")
    if not v["last_third_sharpe"] > 0:
        reasons.append(f"Sharpe {v['last_third_sharpe']:.2f} en el último tercio, no positivo")
    vb = v.get("vs_benchmark")
    if vb is not None and not vb["ci_low"] > 0:
        reasons.append(f"IC 95% de ΔSharpe vs benchmark incluye 0 [{vb['ci_low']:.2f}, {vb['ci_high']:.2f}]")
    return "NO PASA: " + "; ".join(reasons) if reasons else "PASA"


def to_jsonable(obj):
    if isinstance(obj, dict):
        return {k: to_jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (np.floating, np.integer)):
        return obj.item()
    if isinstance(obj, float) and not np.isfinite(obj):
        return None
    return obj
