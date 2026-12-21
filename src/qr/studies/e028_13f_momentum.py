"""[028] Momentum 12-1 con y sin filtro de altas/aumentos en 13F (fecha de presentación)."""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from qr.backtest.engine import run_backtest
from qr.data.store import (
    DATA_DIR,
    ROOT,
    build_rf_store,
    build_store,
    load_prices,
    load_rf,
)
from qr.positioning import f13
from qr.reports import ReportInput, standard_report
from qr.validation.bootstrap import bootstrap_sharpe_diff
from qr.validation.report import to_jsonable

N_TRIALS = 58
STORE = DATA_DIR / "e028"
REPORTS = ROOT / "reports" / "e028"
COST, STRESS, TOP = 3.0, 3.0, 20


def load_holdings() -> pd.DataFrame:
    """Todas las posiciones; ticker = NaN si no es acción ordinaria/REIT/ADR o no se pudo mapear."""
    h = pd.read_parquet(f13.RAW / "holdings.parquet")
    h["filing_date"] = pd.to_datetime(h["filing_date"])
    ok = h["ticker"].notna() & h["sec_type"].fillna("").str.contains("Common|REIT|ADR", case=False)
    h["ticker"] = h["ticker"].where(ok).str.replace("/", "-", regex=False).str.replace(" ", "-", regex=False)
    return h


def download_prices(tickers: list[str]) -> dict:
    from qr.data.sources import fetch_riskfree, fetch_yahoo

    parts = []
    for i in range(0, len(tickers), 200):
        try:
            parts.append(fetch_yahoo(tickers[i : i + 200], start="2012-01-01"))
        except RuntimeError:
            continue
    raw = pd.concat(parts, ignore_index=True)
    man = build_store(raw, STORE)
    build_rf_store(fetch_riskfree("2012-01-01"), STORE)
    return man


def month_ends(index: pd.DatetimeIndex) -> pd.DatetimeIndex:
    return pd.DatetimeIndex(index.to_series().groupby(index.to_period("M")).max().values)


def run(n_boot: int = 2000) -> dict:
    h_all = load_holdings()
    acts = f13.actions(h_all)  # con todas las posiciones para descartar altas falsas por cambio de CUSIP
    h = h_all[h_all["ticker"].notna()]
    px = load_prices(data_dir=STORE, align="union")
    px = px.loc[:, px.notna().sum() > 260]
    rf = load_rf(STORE)
    me = month_ends(px.index)
    S, U = f13.signal_panel(h, acts, me)
    S_alta, _ = f13.signal_panel(h, acts, me, kinds=("alta",))
    U = U.reindex(columns=px.columns, fill_value=False)
    # inicio: primer fin de mes con ≥ 4 trimestres de 13F por fondo con datos
    nq = h.groupby("fondo")["filing_date"].apply(lambda s: s.drop_duplicates().sort_values().iloc[min(3, s.nunique() - 1)])
    start = pd.Timestamp(nq.median()) + pd.offsets.MonthEnd(1)
    pxf = px.ffill(limit=5)
    variants = {
        "base": f13.momentum_targets(pxf, U, None, TOP),
        "filtrada": f13.momentum_targets(pxf, U, S, TOP),
        "solo_altas": f13.momentum_targets(pxf, U, S_alta, TOP),
        "senal_2": f13.momentum_targets(pxf, U, S, TOP, min_signal=2.0),
    }
    # B&H equiponderado del universo (rebalanceo mensual)
    ew = pd.DataFrame(np.nan, index=pxf.index, columns=pxf.columns)
    for d in pxf.index[~pd.Series(pxf.index.to_period("M"), index=pxf.index).duplicated().to_numpy()]:
        ud = U.index[U.index < d]
        if len(ud) == 0:
            continue
        el = U.loc[ud[-1]] & pxf.loc[d].notna()
        ew.loc[d] = 0.0
        ew.loc[d, el[el].index] = 1.0 / max(1, el.sum())
    # el motor exige precios definidos; antes del listado el peso es 0 y el precio de relleno no afecta
    pxr = pxf.ffill().bfill()
    runs = {k: run_backtest(pxr, v, COST, rf).slice(start) for k, v in {**variants, "ew": ew}.items()}
    stress = run_backtest(pxr, variants["filtrada"], COST * STRESS, rf).slice(start)
    ex = lambda r: r.returns - r.rf
    test = bootstrap_sharpe_diff(ex(runs["filtrada"]), ex(runs["base"]), n_boot)
    rep_f = standard_report(ReportInput("028", "Momentum 12-1 top 20 filtrado por 13F", "ver RESEARCH_LOG [028]",
                                        runs["filtrada"], runs["ew"], N_TRIALS, stress=stress,
                                        notes=["Benchmark: equiponderado del universo 13F punto en el tiempo."]),
                            REPORTS / "filtrada", n_boot)
    rep_b = standard_report(ReportInput("028-base", "Momentum 12-1 top 20 sin filtro", "rama de control",
                                        runs["base"], runs["ew"], N_TRIALS), REPORTS / "base", n_boot)
    diag = {k: bootstrap_sharpe_diff(ex(runs[k]), ex(runs["base"]), n_boot) for k in ("solo_altas", "senal_2")}
    # retorno medio posterior de valores con señal frente al resto del universo
    fwd = {}
    for m in (1, 3, 6):
        r = pxf.shift(-21 * m) / pxf - 1
        rr = r.reindex(S.index[S.index >= start])
        sig = S.reindex(index=rr.index, columns=rr.columns, fill_value=0) >= 1
        uni = U.reindex(index=rr.index, columns=rr.columns, fill_value=False)
        a = rr.where(sig & uni).stack().mean()
        b = rr.where(~sig & uni).stack().mean()
        fwd[f"{m}m"] = {"con_senal": float(a), "resto": float(b), "dif": float(a - b)}
    out = {
        "inicio": str(start.date()),
        "n_tickers_precio": int(px.shape[1]),
        "universo_medio": float(U.loc[U.index >= start].sum(axis=1).mean()),
        "con_senal_medio": float((S.loc[S.index >= start] >= 1).sum(axis=1).mean()),
        "prueba_filtrada_menos_base": test,
        "dsr_filtrada": rep_f["dsr"],
        "pasa": bool(test["ci_low"] > 0 and rep_f["dsr"] >= 0.95),
        "sharpe": {k: r.summary()["sharpe"] for k, r in runs.items()},
        "cagr": {k: r.summary()["cagr"] for k, r in runs.items()},
        "max_dd": {k: r.summary()["max_dd"] for k, r in runs.items()},
        "diagnosticos": diag,
        "retorno_posterior": fwd,
        "base_vs_ew": rep_b["delta_sharpe"],
    }
    (ROOT / "reports" / "e028_13f_momentum.json").write_text(json.dumps(to_jsonable(out), indent=1, ensure_ascii=False, default=str))
    return out
