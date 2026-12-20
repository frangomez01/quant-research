"""Informe estándar de replicación: lo anunciado, lo reproducido y lo que no se anuncia."""
from __future__ import annotations

from collections.abc import Callable

import numpy as np
import pandas as pd

from qr.backtest.metrics import summary
from qr.validation.bootstrap import bootstrap_sharpe_diff
from qr.validation.stats import dsr

from .trades import exposure_matched, trade_stats, trades_to_daily, year_stats

COST_SCENARIOS = {"x1": (1.0, 0.0), "x2": (2.0, 0.0), "x3": (3.0, 0.0), "cfd": (1.0, 0.025)}


def _slice_trades(trades: pd.DataFrame, start, end) -> pd.DataFrame:
    m = pd.Series(True, index=trades.index)
    if start is not None:
        m &= trades["entry_date"] >= pd.Timestamp(start)
    if end is not None:
        m &= trades["exit_date"] <= pd.Timestamp(end)
    return trades[m]


def period_report(trades: pd.DataFrame, bars: pd.DataFrame, rf_d: pd.Series, cost_bps: float,
                  start=None, end=None, financing: float = 0.0, n_trials: int = 1,
                  n_boot: int = 0) -> dict:
    """Métricas de la estrategia, B&H y B&H a igual exposición en [start, end]."""
    daily = trades_to_daily(trades, bars["aclose"], cost_bps, rf_d, financing).loc[start:end]
    bh = bars["aclose"].pct_change().loc[daily.index]
    rf = rf_d.reindex(daily.index).fillna(0.0)
    expo = float(daily["held"].mean())
    bh_e = exposure_matched(bh, expo, rf)
    tr = _slice_trades(trades, start, end)
    out = {
        "strategy": {**summary(daily["ret"], rf=rf), **year_stats(daily["ret"]), "exposure": expo,
                     **trade_stats(tr, cost_bps, financing)},
        "buy_hold": {**summary(bh, rf=rf), **{k: v for k, v in year_stats(bh).items() if k != "by_year"}},
        "buy_hold_same_exposure": summary(bh_e, rf=rf),
    }
    ex = daily["ret"] - rf
    out["dsr"] = float(dsr(ex, n_trials)) if n_trials else float("nan")
    out["n_trials"] = n_trials
    if n_boot:
        out["delta_sharpe_vs_bh"] = bootstrap_sharpe_diff(ex, bh - rf, n_boot=n_boot)
    return out


def grid(make_trades: Callable[..., pd.DataFrame], params: list[dict], bars: pd.DataFrame,
         rf_d: pd.Series, cost_bps: float, periods: dict[str, tuple]) -> pd.DataFrame:
    """Sharpe de la estrategia y de B&H por combinación de parámetros y periodo."""
    rows = []
    for p in params:
        tr = make_trades(**p)
        for name, (a, b) in periods.items():
            r = period_report(tr, bars, rf_d, cost_bps, a, b)
            s = r["strategy"]
            rows.append({**p, "period": name, "sharpe": s["sharpe"], "bh_sharpe": r["buy_hold"]["sharpe"],
                         "cagr": s["cagr"], "max_dd": s["max_dd"], "exposure": s["exposure"],
                         "win_rate": s.get("win_rate", np.nan), "profit_factor": s.get("profit_factor", np.nan),
                         "n_trades": s.get("n_trades", 0)})
    g = pd.DataFrame(rows)
    g["beats_bh"] = g["sharpe"] > g["bh_sharpe"]
    return g


def reproduces(announced: dict, got: dict, wr_tol: float = 0.05, pf_tol: float = 0.25) -> bool:
    return (abs(got["win_rate"] - announced["win_rate"]) <= wr_tol
            and abs(got["profit_factor"] - announced["profit_factor"]) <= pf_tol)


def verdict(full: dict, prev: dict, repro: dict, pf_x2: float, grid_share: float,
            top5: float | None = None) -> tuple[str, str]:
    """Reglas pre-registradas en RESEARCH_LOG [019]. `top5`: concentración con la definición de operación
    del reel cuando difiere de la del backtest (momentum: cada revisión mensual es una operación)."""
    s_prev, b_prev = prev["strategy"]["sharpe"], prev["buy_hold"]["sharpe"]
    s_rep, b_rep = repro["strategy"]["sharpe"], repro["buy_hold"]["sharpe"]
    pf1 = full["strategy"].get("profit_factor", np.nan)
    if (s_prev <= b_prev and s_rep <= b_rep) or pf1 <= 1:
        why = ("PF ≤ 1 con costes ×1" if pf1 <= 1 else
               f"Sharpe ≤ B&H antes de 2016 ({s_prev:.2f} vs {b_prev:.2f}) y en 2016-23 ({s_rep:.2f} vs {b_rep:.2f})")
        return "descartar", why
    ci = full.get("delta_sharpe_vs_bh", {}).get("ci_low", np.nan)
    top5 = full["strategy"].get("top5_share_of_profit", np.nan) if top5 is None else top5
    checks = {
        f"DSR {full['dsr']:.2f} ≥ 0,95": full["dsr"] >= 0.95,
        f"IC95% ΔSharpe > 0 (inf. {ci:+.2f})": ci > 0,
        f"PF ×2 costes {pf_x2:.2f} > 1": pf_x2 > 1,
        f"Sharpe > B&H antes de 2016 ({s_prev:.2f} vs {b_prev:.2f})": s_prev > b_prev,
        f"Sharpe > B&H 2016-23 ({s_rep:.2f} vs {b_rep:.2f})": s_rep > b_rep,
        f"parrilla {grid_share:.0%} ≥ 2/3": grid_share >= 2 / 3,
        f"top-5 operaciones {top5:.0%} < 50%": (top5 < 0.5) if np.isfinite(top5) else False,
    }
    failed = [k for k, ok in checks.items() if not ok]
    if not failed:
        return "candidata a paper trading", "cumple todos los criterios pre-registrados"
    return "seguir investigando", "falla: " + "; ".join(failed)
