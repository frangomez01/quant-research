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


def crash_test(ex: pd.Series, bex: pd.Series, crash_loss: pd.Series, bench_loss: float, n_trials: int,
               var_trials: float | None, n_boot: int, periods: int, seed: int) -> dict:
    """Repite DSR e IC de ΔSharpe añadiendo un desplome el día en que más daño hace a la estrategia."""
    loss = crash_loss.reindex(ex.index)
    if loss.isna().any() or (loss < 0).any():
        raise ValueError("crash_loss debe cubrir todos los días evaluados, en positivo (0 = sin posición)")
    day = loss.idxmax()
    ex, bex = ex.copy(), bex.copy()
    ex.loc[day], bex.loc[day] = -float(loss.loc[day]), -bench_loss
    return {"day": str(day.date()), "loss": float(loss.loc[day]), "dsr": dsr(ex, n_trials, var_trials),
            "vs_benchmark": bootstrap_sharpe_diff(ex, bex, n_boot, periods=periods, seed=seed)}


def validate(res: BacktestResult, bench: BacktestResult | None = None, n_trials: int = 1,
             var_trials: float | None = None, n_boot: int = 2000, seed: int = 0, sells_options: bool = False,
             crash_loss: pd.Series | None = None, bench_crash_loss: float = 0.20) -> dict:
    """Con `sells_options=True` es obligatorio `crash_loss`: por día, fracción del patrimonio que se perdería si el
    subyacente cayera un 20 % de golpe (riesgo definido: pasar del valor de la víspera a la pérdida máxima, más el coste de cierre).
    `bench_crash_loss`: lo que pierde el benchmark ese día (0,20 × su exposición). Ver [042].
    """
    if sells_options and (crash_loss is None or bench is None):
        raise ValueError("una estrategia que vende opciones necesita crash_loss y benchmark: el desplome es obligatorio")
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
        if sells_options:
            out["crash_test"] = crash_test(ex, bex, crash_loss, bench_crash_loss, n_trials, var_trials, n_boot, P, seed)
    out["verdict"] = verdict(out)
    return out


def verdict(v: dict) -> str:
    """Criterio del proyecto: DSR >= 0.95, Sharpe > 0 en el último tercio y, si hay benchmark, IC de la diferencia > 0.
    Si vende opciones, DSR e IC deben cumplirse también con un desplome añadido.

    Último tercio ([041]) y desplome ([042]), obligatorios desde 2026-12-25; los veredictos anteriores no se recalculan.
    """
    reasons = []
    if not v["dsr"] >= 0.95:
        reasons.append(f"DSR {v['dsr']:.2f} < 0.95 con N={v['n_trials']}")
    if not v["last_third_sharpe"] > 0:
        reasons.append(f"Sharpe {v['last_third_sharpe']:.2f} en el último tercio, no positivo")
    vb = v.get("vs_benchmark")
    if vb is not None and not vb["ci_low"] > 0:
        reasons.append(f"IC 95% de ΔSharpe vs benchmark incluye 0 [{vb['ci_low']:.2f}, {vb['ci_high']:.2f}]")
    ct = v.get("crash_test")
    if ct is not None and not (ct["dsr"] >= 0.95 and ct["vs_benchmark"]["ci_low"] > 0):
        reasons.append(f"no aguanta el desplome simulado (pierde {ct['loss']:.1%}; DSR {ct['dsr']:.2f}, "
                       f"IC de ΔSharpe desde {ct['vs_benchmark']['ci_low']:.2f})")
    return "NO PASA: " + "; ".join(reasons) if reasons else "PASA"


def to_jsonable(obj):
    if isinstance(obj, dict):
        return {k: to_jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (np.floating, np.integer)):
        return obj.item()
    if isinstance(obj, float) and not np.isfinite(obj):
        return None
    return obj
