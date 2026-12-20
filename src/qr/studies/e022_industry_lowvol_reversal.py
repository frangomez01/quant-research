"""[022] Baja volatilidad y [023] reversión a largo plazo entre las 12 industrias de French (RESEARCH_LOG [022]-[023])."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from qr.data.store import ROOT
from qr.studies.e020_industry_momentum import (
    load_industries,
    load_rf_monthly,
    momentum_weights,
    run_strategy,
    stats,
)
from qr.validation.bootstrap import bootstrap_sharpe_diff
from qr.validation.report import to_jsonable
from qr.validation.stats import dsr

N_TRIALS = 47
END = "1993-12"


def _bottom(score: pd.DataFrame, top: int) -> pd.DataFrame:
    rank = score.rank(axis=1, ascending=True, method="first")
    w = (rank <= top).astype(float) / top
    return w.where(score.notna().all(axis=1))


def lowvol_weights(r: pd.DataFrame, top: int = 3, window: int = 36) -> pd.DataFrame:
    """Peso del mes t: las `top` industrias con menor desviación típica de t-36 a t-1."""
    return _bottom(r.rolling(window).std().shift(1), top)


def reversal_weights(r: pd.DataFrame, top: int = 3, start: int = 60, end: int = 13) -> pd.DataFrame:
    """Peso del mes t: las `top` industrias con menor retorno compuesto de t-60 a t-13."""
    score = np.log1p(r).rolling(start - end + 1).sum().shift(end)
    return _bottom(score, top)


def _beta(x: pd.Series, b: pd.Series) -> float:
    return float(np.cov(x, b)[0, 1] / b.var())


def _evaluate(s: pd.Series, b: pd.Series, rf: pd.Series, start: str, n_boot: int) -> dict:
    out = {}
    for name, sl in (("completo", slice(start, END)), (f"{start[:4]}-1962", slice(start, "1962-12")),
                     ("1963-1993", slice("1963-01", END)), ("diag_1994-2023", slice("1994-01", "2023-12"))):
        ss, bb, rr = s.loc[sl], b.loc[sl], rf.reindex(s.loc[sl].index)
        out[name] = {"estrategia": stats(ss, rr), "benchmark": stats(bb, rr), "beta": _beta(ss, bb),
                     "dsharpe": bootstrap_sharpe_diff(ss - rr, bb - rr, n_boot, mean_block=6, periods=12)}
    full = s.loc[start:END]
    out["dsr"] = float(dsr(full - rf.reindex(full.index), N_TRIALS))
    out["pasa"] = bool(out["dsr"] >= 0.95 and out["completo"]["dsharpe"]["ci_low"] > 0)
    return out


def run(reports_dir: Path = ROOT / "reports", n_boot: int = 2000) -> int:
    ind, rf = load_industries(), load_rf_monthly()
    b = ind.mean(axis=1)
    rules = {"022_baja_vol": lowvol_weights(ind), "023_reversion": reversal_weights(ind),
             "020_momentum": momentum_weights(ind)}
    out, excess = {}, {}
    for name, w in rules.items():
        s, turn = run_strategy(ind, w)
        start = str(s.index[0])
        excess[name] = (s - b.reindex(s.index)).loc[:END]
        if name.startswith("020"):
            continue
        out[name] = _evaluate(s, b.reindex(s.index), rf, start, n_boot)
        out[name]["desde"] = start
        out[name]["rotacion_anual"] = float(turn.loc[start:END].sum() / (len(s.loc[start:END]) / 12))
        held = w.loc[start:END].gt(0).mean().sort_values(ascending=False)
        out[name]["frecuencia_en_cartera"] = held.round(3).to_dict()
    out["correlacion_excesos"] = pd.DataFrame(excess).dropna().corr().round(3).to_dict()
    reports_dir.mkdir(parents=True, exist_ok=True)
    (reports_dir / "e022_industry_lowvol_reversal.json").write_text(
        json.dumps(to_jsonable(out), indent=2, default=str, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(to_jsonable(out), indent=1, default=str, ensure_ascii=False))
    return 0
