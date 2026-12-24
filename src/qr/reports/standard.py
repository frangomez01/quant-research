"""Informe estándar por estrategia (fase 0.1).

Mismo formato para todo: un Markdown, un JSON y dos figuras en reports/<carpeta>/.
Responde siempre a las mismas preguntas, en este orden:

1. ¿Bate a buy & hold del mismo universo? Sharpe y MaxDD frente al benchmark, en todo el
   periodo y separado en IS / OOS.
2. ¿Es suerte? DSR con el N global, IC bootstrap del Sharpe y del ΔSharpe pareado, IC del MaxDD,
   p-valor frente a las propias posiciones desplazadas en el tiempo.
3. ¿Sobrevive a costes realistas? Coste anual y Sharpe con costes de estrés.
4. ¿Cómo pierde? Peor mes, CVaR 5% mensual, duración del drawdown, años malos.

Veredicto: el del proyecto (`validate`): DSR ≥ 0,95 e IC95% de ΔSharpe > 0.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

from qr.backtest.engine import BacktestResult
from qr.backtest.metrics import calmar
from qr.validation.bootstrap import bootstrap_max_dd_diff
from qr.validation.nulls import monthly_cvar, shifted_null
from qr.validation.report import to_jsonable, validate


@dataclass
class ReportInput:
    """Todo lo que necesita el informe de una estrategia."""

    id: str  # ID del RESEARCH_LOG, p. ej. "027a"
    name: str
    hypothesis: str
    res: BacktestResult  # neto con costes base
    bench: BacktestResult  # mismo universo, mismos costes
    n_trials: int
    prices: pd.DataFrame | None = None  # para la nula de desplazamiento
    stress: BacktestResult | None = None  # misma estrategia con costes de estrés
    stress_mult: float = 3.0
    oos_start: str | None = None  # fecha de corte IS / OOS
    notes: list[str] = field(default_factory=list)


def _row(r: pd.Series, rf: pd.Series, periods: int) -> dict:
    from qr.backtest.metrics import summary

    s = summary(r, periods, rf=rf.reindex(r.index).fillna(0.0))
    m = (1 + r).groupby(r.index.to_period("M")).prod() - 1
    return {
        "sharpe": s["sharpe"],
        "cagr": s["cagr"],
        "vol": s["vol"],
        "max_dd": s["max_dd"],
        "max_dd_dias": s["max_dd_days"],
        "calmar": calmar(r, periods),
        "peor_mes": float(m.min()),
        "cvar5_mensual": monthly_cvar(r),
        "skew_mensual": float(m.skew()),
    }


def compute(inp: ReportInput, n_boot: int = 2000) -> dict:
    res, bench = inp.res, inp.bench.slice(inp.res.returns.index[0], inp.res.returns.index[-1])
    P = res.periods
    v = validate(res, bench, n_trials=inp.n_trials, n_boot=n_boot)
    periods = {"completo": (None, None)}
    if inp.oos_start:
        cut = pd.Timestamp(inp.oos_start)
        periods["IS"] = (None, cut - pd.Timedelta(days=1))
        periods["OOS"] = (cut, None)
    tabla = {}
    for k, (a, b) in periods.items():
        s, bb = res.slice(a, b), bench.slice(a, b)
        if len(s.returns) < P // 2:
            continue
        tabla[k] = {"estrategia": _row(s.returns, s.rf, P), "benchmark": _row(bb.returns, bb.rf, P)}
    S = res.summary()
    out = {
        "id": inp.id,
        "nombre": inp.name,
        "hipotesis": inp.hypothesis,
        "desde": S["start"],
        "hasta": S["end"],
        "anos": S["years"],
        "n_trials": inp.n_trials,
        "tabla": tabla,
        "exposicion_neta": S["net_exposure"],
        "rotacion_anual": S["turnover_annual"],
        "coste_anual": S["cost_drag_annual"],
        "dsr": v["dsr"],
        "psr_vs_0": v["psr_vs_0"],
        "min_track_record_anos": v["min_track_record_years"],
        "bootstrap_sharpe": v["bootstrap_sharpe"],
        "delta_sharpe": v["vs_benchmark"],
        "bootstrap_max_dd": v["bootstrap_max_dd"],
        "delta_max_dd": bootstrap_max_dd_diff(res.returns, bench.returns, n_boot),
        "veredicto": v["verdict"],
        "notas": inp.notes,
    }
    if inp.stress is not None:
        st = inp.stress.slice(res.returns.index[0], res.returns.index[-1])
        out["estres"] = {"mult": inp.stress_mult, "sharpe": st.summary()["sharpe"], "coste_anual": st.summary()["cost_drag_annual"]}
    if inp.prices is not None:
        out["p_desplazamiento"] = shifted_null(res, inp.prices)
    yr = lambda r: (1 + r).groupby(r.index.year).prod() - 1
    out["anual"] = pd.DataFrame({"estrategia": yr(res.returns), "benchmark": yr(bench.returns)}).to_dict(orient="index")
    return out


def _pct(x: float) -> str:
    return "—" if x is None or not np.isfinite(x) else f"{100 * x:.1f}%"


def _num(x: float, d: int = 2) -> str:
    return "—" if x is None or not np.isfinite(x) else f"{x:.{d}f}"


def to_markdown(r: dict, fig_names: list[str]) -> str:
    L = [f"# [{r['id']}] {r['nombre']}", "", f"**Veredicto: {r['veredicto']}**", "",
         f"- Hipótesis: {r['hipotesis']}", f"- Periodo: {r['desde']} → {r['hasta']} ({r['anos']} años). N global = {r['n_trials']}.",
         f"- Exposición neta media {_pct(r['exposicion_neta'])}; rotación {_num(r['rotacion_anual'], 1)}×/año; coste {_pct(r['coste_anual'])}/año."]
    if "estres" in r:
        e = r["estres"]
        L.append(f"- Con costes ×{e['mult']:g}: Sharpe {_num(e['sharpe'])} (coste {_pct(e['coste_anual'])}/año).")
    L += ["", "## 1. Frente a buy & hold del mismo universo", "",
          "| Tramo | | Sharpe | CAGR | Vol | MaxDD | Calmar | Peor mes | CVaR5% mes |", "|---|---|---|---|---|---|---|---|---|"]
    for k, t in r["tabla"].items():
        for lab, d in (("estrategia", t["estrategia"]), ("B&H", t["benchmark"])):
            L.append(f"| {k} | {lab} | {_num(d['sharpe'])} | {_pct(d['cagr'])} | {_pct(d['vol'])} | {_pct(d['max_dd'])} | "
                     f"{_num(d['calmar'])} | {_pct(d['peor_mes'])} | {_pct(d['cvar5_mensual'])} |")
    ds, dd = r["delta_sharpe"], r["delta_max_dd"]
    bs = r["bootstrap_sharpe"]
    L += ["", "## 2. ¿Suerte?", "",
          (f"- DSR = **{_num(r['dsr'])}** con N = {r['n_trials']} (umbral 0,95). PSR frente a 0: {_num(r['psr_vs_0'])}. "
          f"Historia mínima para PSR 95%: {_num(r['min_track_record_anos'], 1)} años."),
          f"- Sharpe {_num(bs['sharpe'])}, IC95% bootstrap [{_num(bs['ci_low'])}, {_num(bs['ci_high'])}].",
          f"- ΔSharpe frente a B&H: **{_num(ds['diff'])}**, IC95% [{_num(ds['ci_low'])}, {_num(ds['ci_high'])}], P(Δ ≤ 0) = {_num(ds['p_le_0'])}.",
          f"- ΔMaxDD (positivo = cae menos): mediana {_pct(dd['diff_median'])}, IC95% [{_pct(dd['ci_low'])}, {_pct(dd['ci_high'])}].",
          f"- MaxDD bootstrap: mediana {_pct(r['bootstrap_max_dd']['max_dd_median'])}, peor 2,5% {_pct(r['bootstrap_max_dd']['max_dd_worst'])}."]
    if "p_desplazamiento" in r:
        L.append(f"- p-valor frente a sus propias posiciones desplazadas al azar: {_num(r['p_desplazamiento'], 3)}.")
    L += ["", "## 3. Años", "", "| Año | Estrategia | B&H |", "|---|---|---|"]
    for y, d in r["anual"].items():
        L.append(f"| {y} | {_pct(d['estrategia'])} | {_pct(d['benchmark'])} |")
    if r["notas"]:
        L += ["", "## Notas", ""] + [f"- {n}" for n in r["notas"]]
    L += ["", "## Figuras", ""] + [f"![]({f})" for f in fig_names]
    return "\n".join(L) + "\n"


def figures(inp: ReportInput, out_dir: Path) -> list[str]:
    import matplotlib.pyplot as plt

    res = inp.res
    bench = inp.bench.slice(res.returns.index[0], res.returns.index[-1])
    eq, be = res.equity, bench.equity
    fig, axes = plt.subplots(2, 1, figsize=(10, 6), sharex=True, gridspec_kw={"height_ratios": [2, 1]})
    axes[0].semilogy(eq.index, eq, label=inp.name)
    axes[0].semilogy(be.index, be, label="B&H mismo universo", alpha=0.8)
    axes[0].set_ylabel("equity (log)")
    axes[0].legend(fontsize=8)
    axes[0].set_title(f"[{inp.id}] {inp.name}", fontsize=10)
    for e, lab in ((eq, None), (be, None)):
        axes[1].plot(e.index, e / e.cummax() - 1, lw=0.9, label=lab)
    axes[1].set_ylabel("drawdown")
    if inp.oos_start:
        for ax in axes:
            ax.axvline(pd.Timestamp(inp.oos_start), color="k", ls="--", lw=0.8)
        axes[0].text(pd.Timestamp(inp.oos_start), axes[0].get_ylim()[1], " OOS →", va="top", fontsize=8)
    for ax in axes:
        ax.grid(True, alpha=0.3)
    fig.tight_layout()
    f1 = out_dir / "equity_dd.png"
    fig.savefig(f1, dpi=110)
    plt.close(fig)

    yr = lambda r: (1 + r).groupby(r.index.year).prod() - 1
    a, b = yr(res.returns), yr(bench.returns)
    fig, ax = plt.subplots(figsize=(10, 3.5))
    x = np.arange(len(a))
    ax.bar(x - 0.2, 100 * a, 0.4, label=inp.name)
    ax.bar(x + 0.2, 100 * b.reindex(a.index), 0.4, label="B&H")
    ax.set_xticks(x, a.index, rotation=90, fontsize=7)
    ax.set_ylabel("%")
    ax.axhline(0, color="k", lw=0.6)
    ax.legend(fontsize=8)
    ax.grid(True, axis="y", alpha=0.3)
    fig.tight_layout()
    f2 = out_dir / "annual.png"
    fig.savefig(f2, dpi=110)
    plt.close(fig)
    return [f1.name, f2.name]


def standard_report(inp: ReportInput, out_dir: Path, n_boot: int = 2000, make_figures: bool = True) -> dict:
    """Escribe report.md, report.json y las figuras en out_dir. Devuelve el dict del JSON."""
    out_dir.mkdir(parents=True, exist_ok=True)
    r = compute(inp, n_boot)
    figs = figures(inp, out_dir) if make_figures else []
    (out_dir / "report.json").write_text(json.dumps(to_jsonable(r), indent=1, ensure_ascii=False, default=str))
    (out_dir / "report.md").write_text(to_markdown(r, figs))
    return r


def comparison_table(reports: list[dict]) -> pd.DataFrame:
    """Una fila por estrategia, para el informe comparativo."""
    rows = []
    for r in reports:
        full = r["tabla"]["completo"]
        oos = r["tabla"].get("OOS")
        rows.append({
            "id": r["id"], "estrategia": r["nombre"], "desde": r["desde"],
            "sharpe": full["estrategia"]["sharpe"], "sharpe_bh": full["benchmark"]["sharpe"],
            "dsharpe": r["delta_sharpe"]["diff"], "ic_lo": r["delta_sharpe"]["ci_low"], "ic_hi": r["delta_sharpe"]["ci_high"],
            "sharpe_oos": oos["estrategia"]["sharpe"] if oos else np.nan,
            "sharpe_bh_oos": oos["benchmark"]["sharpe"] if oos else np.nan,
            "max_dd": full["estrategia"]["max_dd"], "max_dd_bh": full["benchmark"]["max_dd"],
            "cagr": full["estrategia"]["cagr"], "cagr_bh": full["benchmark"]["cagr"],
            "dsr": r["dsr"], "p_desplaz": r.get("p_desplazamiento", np.nan),
            "sharpe_estres": r.get("estres", {}).get("sharpe", np.nan),
            "veredicto": "PASA" if r["veredicto"] == "PASA" else "NO",
        })
    return pd.DataFrame(rows)
