"""[027] Fase 0: reevaluación de SMA, SMA+ADX, RSI+Bollinger, momentum XS y selector de
régimen en el Dow (29 componentes a 2023-12) y en cripto (BTC, ETH), con el informe estándar."""
from __future__ import annotations

import json

import pandas as pd

from qr.backtest.costs import cost_vector
from qr.backtest.engine import BacktestResult, run_backtest
from qr.data.store import (
    DATA_DIR,
    ROOT,
    build_rf_store,
    build_store,
    load_ohlc,
    load_prices,
    load_rf,
)
from qr.reports import ReportInput, comparison_table, standard_report
from qr.strategies.base import periodic_rebalance
from qr.strategies.baselines import sma_cross
from qr.strategies.published import rsi_bollinger, xs_momentum
from qr.strategies.regime import regime_selector
from qr.validation.bootstrap import bootstrap_sharpe_diff
from qr.validation.report import to_jsonable

N_TRIALS = 57
STRESS = 3.0
STORE = DATA_DIR / "e027"
REPORTS = ROOT / "reports" / "e027"

DOW = ["AAPL", "AMGN", "AXP", "BA", "CAT", "CRM", "CSCO", "CVX", "DIS", "GS", "HD", "HON", "IBM", "INTC",
       "JNJ", "JPM", "KO", "MCD", "MMM", "MRK", "MSFT", "NKE", "PG", "TRV", "UNH", "V", "VZ", "WMT"]  # WBA: sin datos en Yahoo (excluida en 2025), ver [027]
CRYPTO = ["BTC-USD", "ETH-USD"]
UNIVERSES = {
    "dow": {"tickers": DOW, "oos_start": "2017-01-01", "periods": 252, "rules": ["a", "b", "c", "d", "e"]},
    "cripto": {"tickers": CRYPTO, "oos_start": "2021-01-01", "periods": 365, "rules": ["a", "b", "c", "e"]},
}
NAMES = {"a": "SMA 20/50", "b": "SMA 20/50 + ADX>20", "c": "RSI + Bollinger", "d": "Momentum XS 12-1 top 5",
         "e": "Selector de régimen (ADX + pendiente SMA50)"}
HYP = {
    "a": "las tendencias de precio persisten semanas (infrarreacción, flujos lentos); salir en caídas evita la cola.",
    "b": "filtrar con ADX deja solo las tendencias fuertes y evita los cruces falsos en rango.",
    "c": "las caídas bruscas dentro de un rango revierten (sobrerreacción de corto plazo).",
    "d": "momentum entre acciones (Jegadeesh-Titman): los ganadores de 12-1 meses siguen ganando.",
    "e": "seguir la tendencia cuando la hay y comprar caídas cuando no; la regla elige el régimen.",
}


def download() -> dict:
    from qr.data.sources import fetch_riskfree, fetch_yahoo

    raw = fetch_yahoo(DOW + CRYPTO, start="2000-01-01")
    man = build_store(raw, STORE)
    build_rf_store(fetch_riskfree("2000-01-01"), STORE)
    return man


def _equal_weight(f):
    """sma_cross devuelve 1 por activo: escalar a 1/N para no apalancar."""
    def g(prices: pd.DataFrame) -> pd.DataFrame:
        return f(prices) / prices.shape[1]
    return g


def strategy(rule: str, ohlc: dict):
    return {
        "a": lambda: _equal_weight(sma_cross(20, 50)),
        "b": lambda: _equal_weight(sma_cross(20, 50, adx_ohlc=ohlc)),
        "c": lambda: rsi_bollinger(),
        "d": lambda: xs_momentum(252, 21, 5),
        "e": lambda: regime_selector(ohlc),
    }[rule]()


def _start(res: BacktestResult, targets: pd.DataFrame) -> pd.Timestamp:
    """Primer día con posición definida (tras el calentamiento de los indicadores)."""
    first = targets.dropna(how="all")
    first = first[first.abs().sum(axis=1) >= 0].index[0]
    return max(first, res.returns.index[0])


def run_universe(key: str, n_boot: int = 2000) -> tuple[list[dict], dict]:
    u = UNIVERSES[key]
    tk, P = u["tickers"], u["periods"]
    px = load_prices(tk, data_dir=STORE)
    ohlc = load_ohlc(tk, data_dir=STORE)
    rf = load_rf(STORE)
    costs = cost_vector(tk)
    bench_all = run_backtest(px, periodic_rebalance(freq="M")(px), costs, rf, periods=P)
    reports, runs = [], {}
    # inicio común: el del indicador más lento (momentum 12-1 o el selector) para comparar en los mismos días
    starts = {}
    targets = {}
    for rule in u["rules"]:
        tg = strategy(rule, ohlc)(px)
        targets[rule] = tg
        starts[rule] = tg.dropna(how="all").index[0]
    common = max(starts.values())
    for rule in u["rules"]:
        tg = targets[rule]
        res = run_backtest(px, tg, costs, rf, periods=P).slice(common)
        stress = run_backtest(px, tg, cost_vector(tk, STRESS), rf, periods=P).slice(common)
        bench = bench_all.slice(common)
        rid = f"027{key[0]}{rule}"
        inp = ReportInput(
            id=rid, name=f"{NAMES[rule]} — {key}", hypothesis=HYP[rule], res=res, bench=bench, n_trials=N_TRIALS,
            prices=px, stress=stress, stress_mult=STRESS, oos_start=u["oos_start"],
            notes=["Dow: 28 componentes a 2023-12 (sin DOW ni WBA), sesgo de supervivencia declarado."] if key == "dow"
            else ["Cripto: solo BTC y ETH, desde 2017-11; calendario de 7 días."],
        )
        reports.append(standard_report(inp, REPORTS / rid, n_boot=n_boot))
        runs[rule] = res
    # diagnósticos heredados: b − a y e − a, pareados
    diag = {}
    for x in ("b", "e"):
        if x in runs:
            ex = lambda r: r.returns - r.rf
            diag[f"{x}_menos_a"] = bootstrap_sharpe_diff(ex(runs[x]), ex(runs["a"]), n_boot, periods=P)
            oos = pd.Timestamp(u["oos_start"])
            diag[f"{x}_menos_a_OOS"] = bootstrap_sharpe_diff(
                ex(runs[x].slice(oos)), ex(runs["a"].slice(oos)), n_boot, periods=P
            )
    return reports, {"inicio_comun": str(common.date()), **diag}


def run(n_boot: int = 2000) -> dict:
    out, all_reports = {}, []
    for key in UNIVERSES:
        reps, diag = run_universe(key, n_boot)
        all_reports += reps
        out[key] = diag
    table = comparison_table(all_reports)
    REPORTS.mkdir(parents=True, exist_ok=True)
    table.to_csv(REPORTS / "comparison.csv", index=False)
    out["tabla"] = table.to_dict(orient="records")
    out["pasan"] = int((table["veredicto"] == "PASA").sum())
    (ROOT / "reports" / "e027_reevaluation.json").write_text(json.dumps(to_jsonable(out), indent=1, ensure_ascii=False, default=str))
    return out


def comparison_markdown(out: dict) -> str:
    t = pd.DataFrame(out["tabla"])
    L = ["# [027] Informe comparativo de la fase 0", "",
         f"N global = {N_TRIALS}. Criterio: DSR ≥ 0,95 e IC95% de ΔSharpe frente a B&H (equiponderado, mismo universo) > 0.",
         f"**Pasan: {out['pasan']} de {len(t)}.**", "",
         "| id | estrategia | desde | Sharpe (B&H) | ΔSharpe [IC95%] | Sharpe OOS (B&H) | MaxDD (B&H) | CAGR (B&H) | DSR | p desplaz. | Sharpe estrés ×3 | |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in t.itertuples():
        L.append(
            f"| [{r.id}]({r.id}/report.md) | {r.estrategia} | {r.desde} | {r.sharpe:.2f} ({r.sharpe_bh:.2f}) | "
            f"{r.dsharpe:+.2f} [{r.ic_lo:+.2f}, {r.ic_hi:+.2f}] | {r.sharpe_oos:.2f} ({r.sharpe_bh_oos:.2f}) | "
            f"{100 * r.max_dd:.0f}% ({100 * r.max_dd_bh:.0f}%) | {100 * r.cagr:.1f}% ({100 * r.cagr_bh:.1f}%) | "
            f"{r.dsr:.2f} | {r.p_desplaz:.2f} | {r.sharpe_estres:.2f} | {r.veredicto} |"
        )
    L += ["", "## Afirmaciones heredadas (diagnóstico, ΔSharpe pareado)", "", "| universo | comparación | Δ [IC95%] |", "|---|---|---|"]
    for key in UNIVERSES:
        for k, v in out[key].items():
            if isinstance(v, dict):
                L.append(f"| {key} | {k} | {v['diff']:+.2f} [{v['ci_low']:+.2f}, {v['ci_high']:+.2f}] |")
    return "\n".join(L) + "\n"
