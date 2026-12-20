"""[020] Momentum de industrias 1927-1993 con los 12 sectores de Ken French (RESEARCH_LOG [020])."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats as st

from qr.data.store import DATA_DIR, ROOT
from qr.validation.bootstrap import bootstrap_sharpe_diff
from qr.validation.report import to_jsonable
from qr.validation.stats import dsr

N_TRIALS = 44
START, END = "1927-07", "1993-12"
COST_BPS = 10.0
FRENCH_DIR = DATA_DIR / "raw" / "french"


def _first_monthly_block(text: str) -> pd.DataFrame:
    """Primer bloque de filas 'YYYYMM, v1, v2, ...' tras una cabecera ',col1,col2,...'. Valores en %."""
    cols, rows = None, []
    for line in text.splitlines():
        parts = [p.strip() for p in line.split(",")]
        if cols is None:
            if len(parts) > 2 and parts[0] == "" and all(parts[1:]):
                cols = parts[1:]
            continue
        if len(parts) == len(cols) + 1 and len(parts[0]) == 6 and parts[0].isdigit():
            rows.append([pd.Period(f"{parts[0][:4]}-{parts[0][4:]}", "M"), *map(float, parts[1:])])
        elif rows:
            break
    df = pd.DataFrame(rows, columns=["month", *cols]).set_index("month") / 100
    if (df <= -0.99).any().any():
        raise ValueError("valores de dato ausente (-99,99) en el fichero")
    return df


def load_industries(path: Path | None = None) -> pd.DataFrame:
    path = path or next(iter(sorted(FRENCH_DIR.glob("12_Industry_Portfolios*.csv"))))
    return _first_monthly_block(path.read_text(encoding="latin-1")).loc[:"2023-12"]  # holdout sellado


def load_rf_monthly(path: Path | None = None) -> pd.Series:
    path = path or next(p for p in sorted(FRENCH_DIR.glob("F-F_Research_Data_Factors*.csv")) if "daily" not in p.name)
    return _first_monthly_block(path.read_text(encoding="latin-1"))["RF"].loc[:"2023-12"]


def momentum_weights(r: pd.DataFrame, top: int = 3, lookback: int = 12, skip: int = 1) -> pd.DataFrame:
    """Peso del mes t con información hasta el final de t-1: retorno compuesto de t-12 a t-2."""
    gross = np.log1p(r)
    score = gross.rolling(lookback - skip).sum().shift(skip + 1)
    rank = score.rank(axis=1, ascending=False, method="first")
    w = (rank <= top).astype(float) / top
    return w.where(score.notna().all(axis=1))


def run_strategy(r: pd.DataFrame, w: pd.DataFrame) -> tuple[pd.Series, pd.Series]:
    """Retorno mensual neto; la rotación compara pesos objetivo con los pesos tras derivar el mes anterior."""
    w = w.dropna()
    r = r.loc[w.index]
    gross = (w * r).sum(axis=1)
    drift = (w * (1 + r)).div(1 + gross, axis=0).shift(1)
    turnover = (w - drift).abs().sum(axis=1).fillna(1.0)
    return gross - turnover * COST_BPS / 1e4, turnover


def stats(x: pd.Series, rf: pd.Series) -> dict:
    e = x - rf.reindex(x.index)
    eq = (1 + x).cumprod()
    return {"sharpe": float(np.sqrt(12) * e.mean() / e.std()), "cagr": float(eq.iloc[-1] ** (12 / len(x)) - 1),
            "maxdd": float((eq / eq.cummax().clip(lower=1) - 1).min()), "skew": float(st.skew(x, bias=False))}


def run(reports_dir: Path = ROOT / "reports", n_boot: int = 2000) -> int:
    ind, rf = load_industries(), load_rf_monthly()
    w = momentum_weights(ind)
    s, turn = run_strategy(ind, w)
    b = ind.mean(axis=1)
    s, b = s.loc[START:END], b.loc[START:END]
    rf = rf.reindex(s.index)
    out = {}
    for name, sl in (("completo", slice(START, END)), ("1927-1962", slice(START, "1962-12")),
                     ("1963-1993", slice("1963-01", END))):
        ss, bb, rr = s.loc[sl], b.loc[sl], rf.loc[sl]
        out[name] = {"estrategia": stats(ss, rr), "benchmark": stats(bb, rr),
                     "dsharpe": bootstrap_sharpe_diff(ss - rr, bb - rr, n_boot, mean_block=6, periods=12)}
    out["dsr"] = float(dsr(s - rf, N_TRIALS))
    out["rotacion_anual"] = float(turn.loc[START:END].sum() / (len(s) / 12))
    c = out["completo"]["dsharpe"]
    out["pasa"] = bool(out["dsr"] >= 0.95 and c["ci_low"] > 0)
    reports_dir.mkdir(parents=True, exist_ok=True)
    (reports_dir / "e020_industry_momentum.json").write_text(
        json.dumps(to_jsonable(out), indent=2, default=str, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(to_jsonable(out), indent=1, default=str, ensure_ascii=False))
    return 0
