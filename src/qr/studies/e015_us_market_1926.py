"""[015] SMA200 y vol targeting en el mercado de EE. UU. 1926-1993 (RESEARCH_LOG [015]).

Datos: Ken French, F-F_Research_Data_Factors_daily (retorno total CRSP ponderado, en %).
Se corta en 1993-12-31 para no solapar con la muestra de SPY usada en [014].
"""
from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

from qr.data.store import DATA_DIR, ROOT
from qr.studies.e014_aggressive import evaluate
from qr.validation.bootstrap import bootstrap_sharpe_diff
from qr.validation.report import to_jsonable
from qr.validation.stats import dsr

N_TRIALS = 35
END = pd.Timestamp("1993-12-31")
HOLDOUT_START = pd.Timestamp("2024-01-01")
COST_BPS = 3.0
FRENCH_DIR = DATA_DIR / "raw" / "french"
REPORTS_DIR = ROOT / "reports"


def parse_french_daily(text: str) -> pd.DataFrame:
    """Filas 'YYYYMMDD, Mkt-RF, SMB, HML, RF' en %; ignora cabeceras y pie. Devuelve decimales."""
    rows = []
    for line in text.splitlines():
        parts = [p.strip() for p in line.split(",")]
        if len(parts) >= 5 and len(parts[0]) == 8 and parts[0].isdigit():
            rows.append((pd.Timestamp(parts[0]), *map(float, parts[1:5])))
    df = pd.DataFrame(rows, columns=["date", "mkt_rf", "smb", "hml", "rf"]).set_index("date") / 100
    if df.index.has_duplicates or not df.index.is_monotonic_increasing:
        raise ValueError("fechas duplicadas o desordenadas en el CSV de French")
    return df


def load_french(path: Path | None = None) -> pd.DataFrame:
    path = path or next(iter(sorted(FRENCH_DIR.glob("F-F_Research_Data_Factors_daily*"))), None)
    if path is None:
        raise FileNotFoundError(f"falta el CSV/ZIP de French en {FRENCH_DIR}")
    if path.suffix.lower() == ".zip":
        with zipfile.ZipFile(path) as z:
            text = z.read(z.namelist()[0]).decode("latin-1")
    else:
        text = path.read_text(encoding="latin-1")
    df = parse_french_daily(text)
    return df.loc[df.index < HOLDOUT_START]  # holdout sellado (ver [015])


def timing_returns(mkt: pd.Series, rf: pd.Series, weight: pd.Series, cost_bps: float = COST_BPS) -> pd.Series:
    """`weight` decidido al cierre de t se aplica al retorno de t+1. Coste por cambio de peso."""
    w = weight.shift(1)
    dw = w.diff().abs().fillna(0.0)
    r = w * mkt + (1 - w) * rf - dw * cost_bps / 1e4
    return r.dropna()


def sma_signal(level: pd.Series, n: int = 200) -> pd.Series:
    sma = level.rolling(n).mean()
    return (level > sma).astype(float).where(sma.notna())


def vol_target_signal(mkt: pd.Series, lookback: int = 20, target: float = 0.15) -> pd.Series:
    """min(1, target / vol realizada), fijado el primer día de cada semana y mantenido."""
    vol = mkt.rolling(lookback).std() * np.sqrt(252)
    w = (target / vol).clip(upper=1.0)
    per = mkt.index.to_period("W")
    first = pd.Series(np.r_[True, per[1:] != per[:-1]], index=mkt.index)
    return w.where(first & w.notna()).ffill()


def run(path: Path | None = None, reports_dir: Path = REPORTS_DIR, n_boot: int = 1000) -> int:
    ff = load_french(path).loc[:END]
    mkt = ff["mkt_rf"] + ff["rf"]
    rf = ff["rf"]
    level = (1 + mkt).cumprod()
    strategies = {"015a SMA200": sma_signal(level), "015b vol target": vol_target_signal(mkt)}
    results = {}
    for name, w in strategies.items():
        r = timing_returns(mkt, rf, w)
        r = r.loc[w.first_valid_index():].iloc[1:]
        res = evaluate(name, r, mkt, rf, n_boot)
        res.pop("equity_L")
        ds = bootstrap_sharpe_diff(r - rf.reindex(r.index), (mkt - rf).reindex(r.index), n_boot)
        res["dsr"] = float(dsr(r - rf.reindex(r.index), N_TRIALS))
        res["dsharpe"] = ds
        wl = w.reindex(r.index)
        res["exposicion"] = float(wl.mean())
        res["cambios_por_anio"] = float((wl.diff().abs() > 0).sum() / (len(r) / 252))
        yearly = pd.DataFrame({"estrategia": (1 + r).groupby(r.index.year).prod() - 1,
                               "mercado": (1 + mkt.reindex(r.index)).groupby(r.index.year).prod() - 1})
        res["anios_peores_mercado"] = yearly.nsmallest(8, "mercado").round(3).to_dict("index")
        results[name] = res
    reports_dir.mkdir(parents=True, exist_ok=True)
    (reports_dir / "e015_us_market_1926.json").write_text(
        json.dumps(to_jsonable(results), indent=2, default=str, ensure_ascii=False), encoding="utf-8")
    for k, v in results.items():
        print(k, json.dumps(to_jsonable(v), default=str, ensure_ascii=False, indent=1))
    return 0
