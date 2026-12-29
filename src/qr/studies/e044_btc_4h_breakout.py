"""[044] Ruptura del rango de 4 horas en BTC con entrada en velas de 15 minutos.

Paso 1 (filtro): ganancia bruta media por operación frente al coste de ida y vuelta más favorable.
Reglas y criterio en el pre-registro del RESEARCH_LOG. No hay parámetros que ajustar.
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from qr.data.binance import load
from qr.data.store import ROOT
from qr.validation.bootstrap import stationary_indices
from qr.validation.report import to_jsonable

BAR = pd.Timedelta(minutes=15)
RANGE = pd.Timedelta(hours=4)
BARS_PER_RANGE = 16
HOLD = pd.Timedelta(hours=4)
COST_RT = {"favorable": 0.0020, "repo": 0.0050, "kraken_taker": 0.0160}   # ida y vuelta
SPLIT = pd.Timestamp("2021-01-01")


def first_breaks(bars: pd.DataFrame, side: int = 1) -> pd.DatetimeIndex:
    """Momento de cierre de la primera vela de 15 min que cierra fuera del rango de la vela de 4 h anterior.

    side=1: por encima del máximo; side=-1: por debajo del mínimo. Una señal como mucho por vela de 4 h.
    La vela de referencia ya está cerrada y completa (16 velas); si no, no hay señal.
    """
    block = bars.index.floor("4h")
    g = bars.groupby(block)
    ref = pd.DataFrame({"high": g["high"].max(), "low": g["low"].min(), "n": g.size()})
    ref = ref[ref["n"] == BARS_PER_RANGE]
    ref.index = ref.index + RANGE                      # el rango se usa en la vela de 4 h siguiente
    lvl = ref["high" if side == 1 else "low"].reindex(block).to_numpy()
    hit = side * (bars["close"].to_numpy() - lvl) > 0  # NaN -> False
    first = pd.Series(bars.index[hit], index=block[hit]).groupby(level=0).first()
    return pd.DatetimeIndex(first.to_numpy()) + BAR


def simulate(bars: pd.DataFrame, side: int = 1, hold: pd.Timedelta = HOLD) -> pd.DataFrame:
    """Entra en la apertura siguiente a la señal y sale en la apertura `hold` después. Una posición a la vez."""
    idx, op = bars.index, bars["open"].to_numpy()
    rows, free = [], idx[0]
    for t in first_breaks(bars, side):
        if t < free:
            continue
        i = idx.searchsorted(t)
        if i == len(idx) or idx[i] != t:               # sin vela inmediata no se entra
            continue
        j = idx.searchsorted(t + hold)                 # si falta la vela, primera apertura disponible
        if j == len(idx):
            break
        rows.append((t, idx[j], op[i], op[j], side * (op[j] / op[i] - 1)))
        free = idx[j]
    return pd.DataFrame(rows, columns=["entry", "exit", "p_in", "p_out", "gross"])


def mean_ci(trades: pd.DataFrame, n_boot: int = 2000, seed: int = 0) -> dict:
    """Media por operación e IC95 % con bootstrap de bloques de operaciones consecutivas (media, 20)."""
    x = trades["gross"].to_numpy()
    m = x[stationary_indices(len(x), n_boot, 20.0, seed)].mean(axis=1)
    lo, hi = np.percentile(m, [2.5, 97.5])
    return {"n": len(x), "mean": x.mean(), "ci": [lo, hi], "median": np.median(x), "sd": x.std(ddof=1),
            "hit": (x > 0).mean(), "win": x[x > 0].mean(), "loss": x[x <= 0].mean()}


def drift(bars: pd.DataFrame, hold: pd.Timedelta = HOLD) -> float:
    """Retorno medio de comprar en cualquier vela y mantener `hold`: lo que da estar dentro sin señal."""
    o = bars["open"]
    return float(np.nanmean(o.reindex(o.index + hold).to_numpy() / o.to_numpy() - 1))


def run(bars: pd.DataFrame | None = None) -> dict:
    bars = load() if bars is None else bars
    tr = simulate(bars)
    main = mean_ci(tr)
    years = (bars.index[-1] - bars.index[0]).days / 365.25
    out = {
        "period": [bars.index[0], bars.index[-1]], "bars": len(bars),
        "main": main, "trades_per_year": len(tr) / years, "drift_4h": drift(bars),
        "exposure": (tr["exit"] - tr["entry"]).sum() / (bars.index[-1] - bars.index[0]),
        "net_mean": {k: main["mean"] - c for k, c in COST_RT.items()},
        "annual_cost": {k: c * len(tr) / years for k, c in COST_RT.items()},
        "gate_pass": bool(main["mean"] > COST_RT["favorable"]),
        "halves": {"2017-2020": mean_ci(tr[tr["entry"] < SPLIT]), "2021-2023": mean_ci(tr[tr["entry"] >= SPLIT])},
        "by_year": {str(y): {"n": len(g), "mean": g["gross"].mean()} for y, g in tr.groupby(tr["entry"].dt.year)},
        "info_short": mean_ci(simulate(bars, -1)),
        "info_horizons": {f"{h}h": {**mean_ci(simulate(bars, 1, pd.Timedelta(hours=h))),
                                    "drift": drift(bars, pd.Timedelta(hours=h))} for h in (1, 12, 24)},
    }
    rep = ROOT / "reports"
    (rep / "e044_btc_4h_breakout.json").write_text(json.dumps(to_jsonable(out), indent=1, ensure_ascii=False, default=str))
    tr.to_csv(rep / "e044_operaciones.csv", index=False, float_format="%.6f")
    return out
