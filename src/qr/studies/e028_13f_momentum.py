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


def load_holdings() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Posiciones por ticker y acciones (calculadas en el PC con todas las posiciones; ver f13.export_public)."""
    h = pd.read_parquet(f13.RAW / "holdings_tickers.parquet")
    acts = pd.read_parquet(f13.RAW / "actions.parquet")
    for d in (h, acts):
        d["filing_date"] = pd.to_datetime(d["filing_date"])
    return h, acts


def download_prices(tickers: list[str], retries: int = 2) -> dict:
    """Precios Yahoo hasta 2023 (nada del holdout). Reintenta los tickers que Yahoo no devolvió
    (falla a ratos con tickers válidos) y descarta los que tienen errores de calidad."""
    import time

    from qr.data.quality import check_prices
    from qr.data.sources import fetch_riskfree, fetch_yahoo

    def fetch(tks: list[str], size: int) -> list[pd.DataFrame]:
        parts = []
        for i in range(0, len(tks), size):
            try:
                parts.append(fetch_yahoo(tks[i : i + size], start="2012-01-01", end="2024-01-01"))
            except RuntimeError:
                pass
            time.sleep(1.0)
        return parts

    parts = fetch(tickers, 200)
    for _ in range(retries):
        got = set(pd.concat(parts)["ticker"]) if parts else set()
        miss = sorted(set(tickers) - got)
        if not miss:
            break
        time.sleep(20)
        parts += fetch(miss, 25)
    raw = pd.concat(parts, ignore_index=True).drop_duplicates(["ticker", "date"])
    bad = sorted({i.ticker for i in check_prices(raw) if i.severity == "error"})
    raw = raw[~raw["ticker"].isin(bad)]
    man = build_store(raw, STORE)
    build_rf_store(fetch_riskfree("2012-01-01", "2024-01-01"), STORE)
    man["descartados_calidad"] = bad
    man["sin_datos_yahoo"] = sorted(set(tickers) - set(raw["ticker"]) - set(bad))
    (STORE / "download_extra.json").write_text(json.dumps({k: man[k] for k in ("descartados_calidad", "sin_datos_yahoo")}, indent=1))
    return man


def month_ends(index: pd.DatetimeIndex) -> pd.DatetimeIndex:
    return pd.DatetimeIndex(index.to_series().groupby(index.to_period("M")).max().values)


def run(n_boot: int = 2000) -> dict:
    h, acts = load_holdings()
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
    # post hoc (no cambian el veredicto): ¿es información de compras o solo "valores con dueños conocidos"?
    H = f13.holders_panel(h, me).reindex(columns=U.columns, fill_value=0.0)
    pop = run_backtest(pxr, f13.momentum_targets(pxf, U, H, TOP, min_signal=2.0), COST, rf).slice(start)
    Ug = U.copy()
    Ug.loc[:, Ug.columns == "GME"] = False
    nog = {k: run_backtest(pxr, f13.momentum_targets(pxf, Ug, sg, TOP), COST, rf).slice(start) for k, sg in (("base", None), ("filtrada", S))}
    m21 = (runs["base"].returns.index.year != 2021)
    post_hoc = {
        "popular_2_menos_base": bootstrap_sharpe_diff(ex(pop), ex(runs["base"]), n_boot),
        "filtrada_menos_popular_2": bootstrap_sharpe_diff(ex(runs["filtrada"]), ex(pop), n_boot),
        "sin_GME_filtrada_menos_base": bootstrap_sharpe_diff(ex(nog["filtrada"]), ex(nog["base"]), n_boot),
        "sin_2021_filtrada_menos_base": bootstrap_sharpe_diff(ex(runs["filtrada"])[m21], ex(runs["base"])[m21], n_boot),
        "popular_2_medio": float((H.loc[H.index >= start] >= 2).sum(axis=1).mean()),
        "sharpe_popular_2": pop.summary()["sharpe"],
    }
    ann = pd.DataFrame({k: (1 + runs[k].returns).groupby(runs[k].returns.index.year).prod() - 1
                        for k in ("base", "filtrada", "ew")})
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
        "post_hoc": post_hoc,
        "anual": ann.round(4).to_dict(orient="index"),
        "retorno_posterior": fwd,
        "base_vs_ew": rep_b["delta_sharpe"],
    }
    (ROOT / "reports" / "e028_13f_momentum.json").write_text(json.dumps(to_jsonable(out), indent=1, ensure_ascii=False, default=str))
    return out
