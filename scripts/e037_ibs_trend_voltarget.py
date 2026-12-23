"""[037] IBS con tendencia, volatilidad objetivo y cartera 80/20: cálculo, tablas y figuras.

Uso: python scripts/download_e037.py && python scripts/e037_ibs_trend_voltarget.py [validacion_2016_2023 | validacion_completa]
Salida: reports/e037_<periodo>.{json,md}, _operaciones.csv, _retornos.csv y reports/figures/e037_<periodo>_*.png
"""
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from qr.backtest.metrics import drawdown
from qr.studies.e037_ibs_trend_voltarget import COST, REPORTS, run

NAMES = {"037a": "1. IBS con tendencia", "037b": "2. Volatilidad objetivo", "037c": "Cartera 80/20",
         "control_b": "Control de la 2 (SPY a peso fijo)", "bh_spy": "SPY buy & hold"}
STYLE = {"037a": ("#257de0", "-"), "037b": ("#f47230", "-"), "037c": ("#00b894", "-"),
         "control_b": ("#666666", ":"), "bh_spy": ("#191919", "-")}
INK, INK2, GRID = "#191919", "#666666", "#e7e7e7"


def es(x: float, d: int = 2) -> str:
    return f"{x:.{d}f}".replace(".", ",").replace("-", "−")


def pct(x: float, d: int = 1) -> str:
    return es(100 * x, d) + " %"


def clean(ax):
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color("#c2c2c2")
    ax.tick_params(colors=INK2, labelsize=9)
    ax.grid(axis="y", color=GRID, lw=0.7)
    ax.set_axisbelow(True)


def fig_curves(o, path):
    fig, (a, b) = plt.subplots(2, 1, figsize=(10, 8), sharex=True, height_ratios=[3, 2], layout="constrained")
    for n in ("bh_spy", "control_b", "037a", "037b", "037c"):
        r = o["_res"][COST][n].returns
        color, ls = STYLE[n]
        a.plot((1 + r).cumprod(), color=color, ls=ls, lw=1.6, label=NAMES[n])
        b.plot(100 * drawdown(r), color=color, ls=ls, lw=1.1)
    a.set_yscale("log")
    lo, hi = a.get_ylim()
    ticks = [t for t in (0.8, 1, 1.5, 2, 3, 4, 6) if lo <= t <= hi]
    a.set_yticks(ticks, [f"{t:g}".replace(".", ",") for t in ticks])
    a.minorticks_off()
    a.set_title("Capital por cada dólar (escala logarítmica)", loc="left", fontsize=11, color=INK)
    b.set_title("Caída desde el máximo (%)", loc="left", fontsize=11, color=INK)
    a.legend(frameon=False, fontsize=9, labelcolor=INK2)
    clean(a), clean(b)
    fig.savefig(path, dpi=160)
    plt.close(fig)


def fig_null(o, path):
    x = o["_null"][COST]["sharpe"]
    s, p95 = o["tabla"]["2pb"]["037a"]["sharpe"], np.percentile(x, 95)
    fig, ax = plt.subplots(figsize=(8, 4), layout="constrained")
    ax.hist(x, bins=40, color="#9dc8f7", edgecolor="white", lw=1)
    top = ax.get_ylim()[1] * 1.12
    ax.set_ylim(0, top)
    for v, c, t, ha in ((p95, INK2, f"Percentil 95: {es(p95)} ", "right"), (s, "#257de0", f" Candidata 1: {es(s)}", "left")):
        ax.axvline(v, color=c, lw=2)
        ax.text(v, top * 0.95, t, ha=ha, fontsize=9, color=INK)
    ax.set_xlim(min(x.min(), s) - 0.05, max(x.max(), s) + 0.25)
    ax.set_title("Sharpe de 1.000 entradas al azar sobre la SMA200", loc="left", fontsize=11, color=INK)
    ax.set_xlabel("Sharpe anualizado", color=INK2, fontsize=9)
    ax.set_ylabel("Simulaciones", color=INK2, fontsize=9)
    clean(ax)
    fig.savefig(path, dpi=160)
    plt.close(fig)


def markdown(o) -> str:
    L = [f"# [037] Tablas: {o['periodo'].replace('_', ' ')}", "",
         f"{o['desde']} → {o['hasta']}. Generado por `scripts/e037_ibs_trend_voltarget.py`; lectura en RESEARCH_LOG [037].", ""]
    for c, title in (("2pb", "Coste base: 2 pb por lado"), ("4pb", "Coste doble: 4 pb por lado")):
        L += [f"## {title}", "", "| | CAGR | Volatilidad | Sharpe | Caída máxima | Exposición media | Operaciones |",
              "|---|---|---|---|---|---|---|"]
        for n, m in o["tabla"][c].items():
            L.append(f"| {NAMES[n]} | {pct(m['cagr'])} | {pct(m['vol'])} | {es(m['sharpe'])} | {pct(m['max_dd'])} "
                     f"| {pct(m['exposicion'], 0)} | {m['ops']} |")
        L.append("")
    L += ["En la 1, operación = compra y venta. En la 2 y su control, cada reajuste de peso.", "",
          "## Sensibilidad de la candidata 1", "",
          "| Entrada | Salida | Operaciones | Sharpe | p95 del azar | Percentil | Gana | Gana con 4 pb |", "|---|---|---|---|---|---|---|---|"]
    yn = {True: "sí", False: "no"}
    L += [f"| {es(g['entrada'])} | {es(g['salida'], 1)} | {g['ops']} | {es(g['sharpe'])} | {es(g['control_p95'])} "
          f"| {es(g['percentil'], 1)} | {yn[g['gana']]} | {yn[g['gana_x2']]} |" for g in o["parrilla_a"]]
    L += ["", "## Sensibilidad de la candidata 2", "",
          "| Objetivo | Ventana | Exposición | Reajustes | Sharpe | Sharpe del control | Gana | Gana con 4 pb |", "|---|---|---|---|---|---|---|---|"]
    L += [f"| {pct(g['objetivo'], 0)} | {g['ventana']} | {pct(g['exposicion'], 0)} | {g['ops']} | {es(g['sharpe'], 3)} "
          f"| {es(g['control'], 3)} | {yn[g['gana']]} | {yn[g['gana_x2']]} |" for g in o["parrilla_b"]]
    L += ["", "## Inferencia", "",
          "| | DSR (N = 124) | ΔSharpe frente a su control [IC95 %] | ΔSharpe frente a SPY [IC95 %] |", "|---|---|---|---|"]
    ci = lambda q: f"{es(q['diff'])} [{es(q['ci_low'])}; {es(q['ci_high'])}]"  # noqa: E731
    L += [f"| {NAMES[n]} | {es(v['dsr'])} | {ci(v['delta_control'])} | {ci(v['delta_spy'])} |" for n, v in o["inferencia"].items()]
    L += ["", "La cartera no tiene control propio: se compara con SPY.", "", "## Correlación de retornos", "",
          f"Candidata 1 con candidata 2: {es(o['correlacion']['037a']['037b'])} diaria y "
          f"{es(o['correlacion_mensual']['037a']['037b'])} mensual. Con SPY: {es(o['correlacion']['037a']['bh_spy'])} la 1 y "
          f"{es(o['correlacion']['037b']['bh_spy'])} la 2 (diaria).", "", "## Resultado por año", "",
          "| Año | " + " | ".join(NAMES.values()) + " |", "|---" * 6 + "|"]
    y = o["por_ano"]
    L += [f"| {k} | " + " | ".join(pct(y[n][k]) for n in NAMES) + " |" for k in y["bh_spy"]]
    if "mitades" in o:
        L += ["", "## Diagnóstico post hoc: dos mitades (sin efecto en los criterios)", "",
              "| Tramo | Sharpe de la 1 | p95 del azar | Percentil | Sharpe de la 2 | Su control |", "|---|---|---|---|---|---|"]
        L += [f"| {m['desde']} → {m['hasta']} | {es(m['sharpe_a'])} | {es(m['p95_a'])} | {es(m['percentil_a'], 1)} "
              f"| {es(m['sharpe_b'])} | {es(m['control_b'])} |" for m in o["mitades"]]
    p = o["periodo"]
    L += ["", f"![Curvas de capital y caídas](figures/e037_{p}_curvas.png)", "", f"![Control al azar](figures/e037_{p}_azar.png)", ""]
    return "\n".join(L)


if __name__ == "__main__":
    period = sys.argv[1] if len(sys.argv) > 1 else "ajuste"
    o = run(period)
    (REPORTS / f"e037_{period}.md").write_text(markdown(o))
    fig_curves(o, REPORTS / "figures" / f"e037_{period}_curvas.png")
    fig_null(o, REPORTS / "figures" / f"e037_{period}_azar.png")
    print(o["criterios"])
