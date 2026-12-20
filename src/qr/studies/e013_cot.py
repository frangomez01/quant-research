"""[013] COT: ¿predice el posicionamiento extremo?, y selector de régimen con y sin COT."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from qr.backtest.costs import cost_vector
from qr.backtest.engine import run_backtest
from qr.data import load_prices, load_rf
from qr.data.store import ROOT, load_ohlc
from qr.positioning.cot import load_cot
from qr.strategies.base import periodic_rebalance
from qr.strategies.regime import regime_selector
from qr.studies.e009_etf_batch import _pair, monthly_cvar, shifted_null
from qr.validation import validate
from qr.validation.bootstrap import bootstrap_sharpe_diff
from qr.validation.report import to_jsonable

ASSETS = ["SPY", "GLD", "USO"]
HIGH, LOW = 0.9, 0.1
HORIZONS = (4, 8)           # semanas
N_TRIALS = 25               # 23 + selector + selector con COT
STRESS = 3.0


def forward_excess(price: pd.Series, rf: pd.Series, dates: pd.DatetimeIndex, weeks: int) -> pd.Series:
    """Retorno en exceso desde el cierre de la sesión siguiente a cada fecha, a `weeks` semanas (5 sesiones cada una)."""
    i = price.index.searchsorted(dates, side="right")    # primera sesión estrictamente posterior
    j = i + 5 * weeks
    ok = j < len(price)
    out = pd.Series(np.nan, index=dates)
    bill = rf.reindex(price.index.union(rf.index)).ffill().reindex(price.index).to_numpy()
    p = price.to_numpy()
    out[ok] = p[j[ok]] / p[i[ok]] - 1 - bill[i[ok]] * weeks / 52
    # sin precio todavía en la fecha de la señal: no hay observación
    out[dates < price.index[0]] = np.nan
    return out


def extreme_spread(pct: np.ndarray, fwd: np.ndarray) -> float:
    hi, lo = fwd[pct >= HIGH], fwd[pct <= LOW]
    return float(hi.mean() - lo.mean()) if len(hi) and len(lo) else np.nan


def shift_test(pct: np.ndarray, fwd: np.ndarray, min_shift: int = 52) -> tuple[float, float]:
    """Diferencia (extremo alto - extremo bajo) y p-valor bilateral por desplazamiento circular.

    Desplazar conserva la persistencia de la señal y el solape de los retornos, que invalidan un t-test.
    Usa todos los desplazamientos posibles de al menos un año.
    """
    obs = extreme_spread(pct, fwd)
    null = np.array([extreme_spread(np.roll(pct, k), fwd) for k in range(min_shift, len(pct) - min_shift)])
    null = null[~np.isnan(null)]
    return obs, float((1 + np.sum(np.abs(null) >= abs(obs))) / (1 + len(null)))


def holm(p: pd.Series) -> pd.Series:
    order = p.sort_values()
    adj = (order * np.arange(len(p), 0, -1)).cummax().clip(upper=1)
    return adj.reindex(p.index)


def episodes(flag: pd.Series) -> int:
    """Rachas de semanas extremas separadas por más de 8 informes: una idea del nº de casos independientes."""
    pos = np.flatnonzero(flag.to_numpy())
    return int(len(pos) > 0) + int(np.sum(np.diff(pos) > 8))


def predictive_table() -> pd.DataFrame:
    rf, rows = load_rf(), []
    for a in ASSETS:
        price = load_prices([a])[a]
        cot = load_cot(a)
        cot = cot[(cot.index >= price.index[0]) & (cot.index <= price.index[-1])]
        for who in ("nc", "c"):
            for w in HORIZONS:
                d = pd.DataFrame({"pct": cot[f"{who}_pct"], "fwd": forward_excess(price, rf, cot.index, w)}).dropna()
                obs, p = shift_test(d["pct"].to_numpy(), d["fwd"].to_numpy())
                half = len(d) // 2
                hi, lo = d["pct"] >= HIGH, d["pct"] <= LOW
                rows.append({"activo": a, "grupo": {"nc": "no comerciales", "c": "comerciales"}[who], "semanas": w,
                             "desde": d.index[0].date(), "n": len(d), "n_alto": int(hi.sum()), "n_bajo": int(lo.sum()),
                             "episodios_alto": episodes(hi), "episodios_bajo": episodes(lo),
                             "ret_alto": d["fwd"][hi].mean(), "ret_bajo": d["fwd"][lo].mean(), "ret_medio": d["fwd"].mean(),
                             "dif": obs, "p": p,
                             "dif_1a_mitad": extreme_spread(*d.iloc[:half].to_numpy().T),
                             "dif_2a_mitad": extreme_spread(*d.iloc[half:].to_numpy().T)})
    t = pd.DataFrame(rows)
    t["p_holm"] = holm(t["p"])
    return t


def crowded_longs() -> pd.DataFrame:
    """True cuando los no comerciales están en su decil más comprado de 3 años."""
    parts = {a: load_cot(a)["nc_pct"] for a in ASSETS}
    df = pd.concat(parts, axis=1).sort_index().ffill()
    return (df >= HIGH).where(df.notna(), False)


def selector_runs(mult: float = 1.0):
    px, rf = load_prices(ASSETS), load_rf()
    ohlc, costs = load_ohlc(ASSETS), cost_vector(ASSETS, mult)
    crowd = crowded_longs()
    tg = {"sin_cot": regime_selector(ohlc)(px), "con_cot": regime_selector(ohlc, crowded=crowd)(px)}
    start = tg["sin_cot"].dropna(how="all").index[0]
    runs = {k: run_backtest(px, t, costs, rf).slice(start) for k, t in tg.items()}
    runs["bench"] = run_backtest(px, periodic_rebalance(freq="M")(px), costs, rf).slice(start)
    return runs, crowd, px


def run(reports_dir: Path = ROOT / "reports", n_boot: int = 2000) -> int:
    table = predictive_table()
    runs, crowd, px = selector_runs()
    stress, _, _ = selector_runs(STRESS)
    b = runs["bench"]
    out: dict = {"prediccion": table.to_dict("records"), "selector": {}}
    for k in ("sin_cot", "con_cot"):
        st = _pair(stress[k], stress["bench"])
        cv = monthly_cvar(stress[k].returns), monthly_cvar(stress["bench"].returns)
        gate = {"dsharpe>=0": st["sharpe"] >= st["bench"], "maxdd<=0.8x": abs(st["max_dd"]) <= 0.8 * abs(st["bench_dd"]),
                "cvar<=bench": cv[0] <= cv[1]}
        out["selector"][k] = {**_pair(runs[k], b), "validacion": validate(runs[k], b, n_trials=N_TRIALS, n_boot=n_boot),
                              "estres": st, "cvar": cv, "puerta": gate, "pasa_puerta": all(gate.values())}
    s, c = runs["sin_cot"], runs["con_cot"]
    out["cot_aporta"] = bootstrap_sharpe_diff(c.returns - c.rf, s.returns - s.rf, n_boot)
    known = crowd.reindex(crowd.index.union(px.index)).ffill().reindex(s.returns.index)
    out["largos_abarrotados_pct_dias"] = known.mean().to_dict()
    out["exposicion_por_activo"] = {k: runs[k].weights.mean().to_dict() for k in runs}

    reports_dir.mkdir(exist_ok=True)
    table.to_csv(reports_dir / "e013_cot_prediccion.csv", index=False)
    (reports_dir / "e013_cot.json").write_text(json.dumps(to_jsonable(out), indent=2, default=str, ensure_ascii=False),
                                               encoding="utf-8")
    with pd.option_context("display.width", 250, "display.max_columns", 30, "display.float_format", "{:.3f}".format):
        print(table.to_string())
        for k, v in out["selector"].items():
            print("\n", k, {x: y for x, y in v.items() if x != "validacion"}, "\n", v["validacion"]["verdict"],
                  v["validacion"]["vs_benchmark"])
        print("\nCOT - sin COT:", out["cot_aporta"])
        print(out["largos_abarrotados_pct_dias"], out["exposicion_por_activo"])
    return 0


def diagnostics(n_boot: int = 2000) -> dict:
    """Posteriores al resultado: ¿de dónde sale la ventaja frente al benchmark? No cambian el veredicto."""
    runs, _, px = selector_runs()
    rf, crowd, out = load_rf(), crowded_longs(), {}
    for k in ("sin_cot", "con_cot"):
        out[f"p_desplazamiento_{k}"] = shifted_null(runs[k], px)
    s0 = runs["bench"].returns.index[0]

    def versus(strategy, bench) -> dict:
        d = bootstrap_sharpe_diff(strategy.returns - strategy.rf, bench.returns - bench.rf, n_boot)
        return {**_pair(strategy, bench), "dif": d["diff"], "ic": [d["ci_low"], d["ci_high"]]}

    for a in ASSETS:
        p, ohlc, c = px[[a]], load_ohlc([a]), cost_vector([a])
        b = run_backtest(p, periodic_rebalance(freq="M")(p), c, rf).slice(s0)
        for k, cr in (("sin_cot", None), ("con_cot", crowd)):
            out[f"{a}_{k}"] = versus(run_backtest(p, regime_selector(ohlc, crowded=cr)(p), c, rf).slice(s0), b)
    two = ["SPY", "GLD"]
    p, c = px[two], cost_vector(two)
    b = run_backtest(p, periodic_rebalance(freq="M")(p), c, rf).slice(s0)
    for k, cr in (("sin_cot", None), ("con_cot", crowd)):
        out[f"sin_USO_{k}"] = versus(run_backtest(p, regime_selector(load_ohlc(two), crowded=cr)(p), c, rf).slice(s0), b)
    return out
