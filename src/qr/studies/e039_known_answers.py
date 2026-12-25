"""[039] Batería de casos de respuesta conocida: ¿acierta el proceso de validación completo?

No prueba ninguna estrategia ni usa datos reales. Simula mundos en los que se sabe si hay ventaja y
los pasa por el mismo camino que una estrategia de verdad: integridad (truncamiento) -> motor con
costes y ejecución en t+1 -> `validate` con el N global -> veredicto. Criterios fijados en el
RESEARCH_LOG [039] antes de ejecutar.
"""
from __future__ import annotations

import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from qr.backtest.checks import LookAheadError, assert_no_lookahead
from qr.backtest.engine import run_backtest
from qr.data.store import ROOT
from qr.strategies.base import buy_and_hold, periodic_rebalance
from qr.validation import bootstrap_sharpe_diff, psr, validate
from qr.validation.report import to_jsonable

YEARS, N_GLOBAL, RF, COST = 15, 124, 0.02, 3.0
MKT_SHARPE, MKT_VOL = 0.45, 0.16
SEED = 39
POWER_GRID = (0.5, 0.75, 1.0, 1.25, 1.5, 2.0)


# --- mundos simulados -------------------------------------------------------------------------

def noise(rng: np.random.Generator, T: int, vol: float = MKT_VOL) -> tuple[np.ndarray, np.ndarray]:
    """Choques diarios con colas gruesas (t de 5 g.l.) y volatilidad persistente. Devuelve (choques, sigma_t)."""
    h = np.empty(T)
    h[0] = 0.0
    z = rng.normal(size=T)
    for t in range(1, T):
        h[t] = 0.98 * h[t - 1] + 0.08 * z[t]
    sig = np.exp(h)
    sig *= vol / np.sqrt(252) / np.sqrt(np.mean(sig ** 2))
    return sig * rng.standard_t(5, T) * np.sqrt(3 / 5), sig


def to_prices(excess: np.ndarray, name: str) -> pd.DataFrame:
    """Precio de un activo con esos retornos en exceso (rf aproximado por días hábiles)."""
    idx = pd.bdate_range("2005-01-03", periods=len(excess) + 1)
    r = np.r_[0.0, np.maximum(excess + RF / 252, -0.95)]
    return pd.DataFrame({name: 100 * np.cumprod(1 + r)}, index=idx)


def random_positions(rng, T: int, mean_hold: float, long_short: bool = True) -> np.ndarray:
    flips = np.cumsum(rng.random(T) < 1 / mean_hold) + rng.integers(2)
    return np.where(flips % 2 == 0, 1.0, -1.0 if long_short else 0.0)


def edge_world(rng, sharpe_gross: float, mean_hold: float = 10, years: int = YEARS, active: float = 1.0):
    """Mercado con deriva + señal que predice parte del retorno durante la fracción `active` inicial.

    La posición p[t] se conoce al cierre de t, el motor la ejecuta en t+1 y cobra el retorno de t+2.
    """
    T = 252 * years
    eps, sig = noise(rng, T)
    p = random_positions(rng, T + 1, mean_hold)
    vol = np.sqrt(np.mean(sig ** 2))
    alpha = np.zeros(T)
    alpha[1:] = sharpe_gross / np.sqrt(252) * vol * p[: T - 1]   # retorno i va del cierre i al i+1
    alpha[int(active * T):] = 0.0
    px = to_prices(MKT_SHARPE / np.sqrt(252) * vol + alpha + eps, "MKT")
    sigdf = pd.DataFrame({"MKT": p}, index=px.index)
    return px, sigdf


def exogenous(sig: pd.DataFrame):
    """Estrategia cuya señal es un dato externo conocido en t (solo opera cuando cambia)."""
    def f(prices):
        s = sig.reindex(prices.index)
        return s.where(s.ne(s.shift(1)).any(axis=1))
    return f


# --- proceso completo -------------------------------------------------------------------------

def audit(strategy, prices, bench_prices=None, n_trials=N_GLOBAL, cost_bps=COST, n_boot=500, seed=0,
          crash=None) -> dict:
    try:
        assert_no_lookahead(strategy, prices, n_cuts=5)  # el valor por defecto al ejecutar el estudio
        clean = True
    except LookAheadError:
        clean = False
    res = run_backtest(prices, strategy(prices), cost_bps, RF)
    bp = prices if bench_prices is None else bench_prices
    options = {} if crash is None else {"sells_options": True, "crash_loss": pd.Series(crash, index=res.returns.index)}
    v = validate(res, run_backtest(bp, buy_and_hold()(bp), cost_bps, RF), n_trials, n_boot=n_boot, seed=seed, **options)
    stats = v["verdict"] == "PASA"
    return {"integridad": clean, "estadistica": stats, "acepta": clean and stats, "dsr_ok": v["dsr"] >= 0.95,
            "tercio_ok": v["last_third_sharpe"] > 0,
            "desplome_ok": "desplome" not in v["verdict"], "ic_ok": v["vs_benchmark"]["ci_low"] > 0, "psr_ok": v["psr_vs_0"] >= 0.95,
            "sharpe": v["bootstrap_sharpe"]["sharpe"]}


# --- casos ------------------------------------------------------------------------------------

def case_noise(rng, **k):
    px, _ = edge_world(rng, 0.0)
    s = pd.DataFrame({"MKT": random_positions(rng, len(px), 20, long_short=False)}, index=px.index)
    return audit(exogenous(s), px, **k)


def case_beta(rng, **k):
    px, _ = edge_world(rng, 0.0)
    return audit(periodic_rebalance({"MKT": 1.5}), px, **k)


def case_selection(rng, **k):
    """La mejor de 124 reglas al azar (largo/corto), declarando N = 124."""
    px, _ = edge_world(rng, 0.0)
    ex = px["MKT"].pct_change().fillna(0.0).to_numpy() - RF / 252
    best, top = None, -np.inf
    for _ in range(N_GLOBAL):
        p = random_positions(rng, len(px), 10)
        w = np.r_[0.0, 0.0, p[:-2]]
        r = w * ex - np.abs(np.diff(w, prepend=0.0)) * COST / 1e4
        sr = r.mean() / r.std()
        if sr > top:
            best, top = p, sr
    return audit(exogenous(pd.DataFrame({"MKT": best}, index=px.index)), px, **k)


def _cost_sharpe(mean_hold: float, bps: float) -> float:
    return 252 / mean_hold * 2 * bps / 1e4 / MKT_VOL


def case_edge(rng, sharpe=2.0, **k):
    """Ventaja real y estable con Sharpe NETO verdadero = `sharpe`."""
    px, s = edge_world(rng, sharpe + _cost_sharpe(10, COST))
    return audit(exogenous(s), px, **k)


def case_dead_edge(rng, **k):
    """Sharpe 4 el primer tercio de la muestra y cero después."""
    px, s = edge_world(rng, 4.0, active=1 / 3)
    return audit(exogenous(s), px, **k)


def case_peek(rng, **k):
    """Mira el retorno que va a cobrar (el de t+2)."""
    px, _ = edge_world(rng, 0.0)
    return audit(lambda p: np.sign(p.pct_change().shift(-2)).fillna(0.0), px, **k)


def case_full_sample_norm(rng, **k):
    """Fuga sutil: compra bajo la recta de tendencia ajustada con TODA la muestra y vende por encima."""
    px, _ = edge_world(rng, 0.0)

    def f(p):
        x, y = np.arange(len(p)), np.log(p["MKT"].to_numpy())
        return pd.DataFrame({"MKT": -np.sign(y - np.polyval(np.polyfit(x, y, 1), x))}, index=p.index)
    return audit(f, px, **k)


def case_costs(rng, **k):
    """Sharpe bruto 2 con rotación alta; el coste deja el Sharpe neto verdadero en 0."""
    px, s = edge_world(rng, 2.0, mean_hold=2)
    return audit(exogenous(s), px, cost_bps=2.0 / _cost_sharpe(2, 1.0), **k)


def _option_seller(rng, loss: float, premium: float, vol: float, **k):
    """Cobra `premium` al año con volatilidad `vol` y pierde `loss` de golpe cada 15 años de media."""
    T = 252 * YEARS
    mkt, _ = edge_world(rng, 0.0)
    ex = rng.normal(premium / 252, vol / np.sqrt(252), T) - loss * (rng.random(T) < 1 / (15 * 252))
    return audit(buy_and_hold(), to_prices(ex, "PUT"), bench_prices=mkt, crash=loss, **k)


def case_hidden_tail(rng, **k):
    """La prima compensa justo un −30 % cada 15 años de media. Sharpe verdadero 0."""
    return _option_seller(rng, 0.30, 0.30 / 15, 0.012, **k)


def case_real_premium(rng, **k):
    """Riesgo definido y prima de verdad: 4 % al año, volatilidad 2 %, desplome −5 %. Sharpe verdadero ~1,5."""
    return _option_seller(rng, 0.05, 0.04, 0.02, **k)


CASES = {  # nombre: (función, respuesta correcta es aceptar, tasa límite)
    "ruido": (case_noise, False, 0.05),
    "beta_apalancada": (case_beta, False, 0.05),
    "seleccion_sobre_ruido": (case_selection, False, 0.05),
    "ventaja_real_sharpe_2": (case_edge, True, 0.80),
    "ventaja_muerta": (case_dead_edge, False, 0.05),
    "look_ahead_t+2": (case_peek, False, 0.0),
    "normalizacion_muestra_completa": (case_full_sample_norm, False, 0.0),
    "costes_anulan_ventaja": (case_costs, False, 0.05),
    "cola_no_vista": (case_hidden_tail, False, 0.05),
    "prima_real_riesgo_definido": (case_real_premium, True, 0.50),
}


def _one(args):
    name, i, kw = args
    rng = np.random.default_rng([SEED, sum(map(ord, name)), i])
    if name.startswith("potencia_"):
        return name, case_edge(rng, sharpe=float(name.split("_")[1]), **kw)
    if name == "nula_psr":
        eps, _ = noise(rng, 252 * YEARS)
        return name, {"p": 1 - psr(eps)}
    if name == "nula_delta":   # dos activos con el mismo Sharpe verdadero y correlación ~0,8
        T = 252 * YEARS
        a, _ = noise(rng, T)
        b, _ = noise(rng, T)
        mu = MKT_SHARPE * MKT_VOL / 252
        d = bootstrap_sharpe_diff(pd.Series(0.8 * a + 0.6 * b + mu), pd.Series(a + mu), kw["n_boot"])
        return name, {"gana": d["ci_low"] > 0, "pierde": d["ci_high"] < 0}
    return name, CASES[name][0](rng, **kw)


def simulate(names, n_worlds: int, n_boot: int = 500, workers: int = 4) -> pd.DataFrame:
    jobs = [(n, i, {"n_boot": n_boot}) for n in names for i in range(n_worlds)]
    if workers == 1:
        out = map(_one, jobs)
        return pd.DataFrame([{"caso": n, **r} for n, r in out])
    with ProcessPoolExecutor(workers) as ex:
        return pd.DataFrame([{"caso": n, **r} for n, r in ex.map(_one, jobs, chunksize=5)])


def run(reports_dir: Path = ROOT / "reports", n_worlds: int = 200, n_boot: int = 500, workers: int = 4) -> int:
    cols = ["integridad", "estadistica", "acepta", "dsr_ok", "tercio_ok", "desplome_ok", "ic_ok", "psr_ok", "sharpe"]
    g = simulate(CASES, n_worlds, n_boot, workers).groupby("caso")[cols].mean().astype(float)
    rows = []
    for name, (_, accept, lim) in CASES.items():
        rate = g.loc[name, "acepta"]
        rows.append({"caso": name, "correcto": "aceptar" if accept else "rechazar", "limite": lim,
                     "cumple": bool(rate >= lim if accept else rate <= lim), **g.loc[name].to_dict()})
    t = pd.DataFrame(rows)
    power = simulate([f"potencia_{s}" for s in POWER_GRID], n_worlds, n_boot, workers).groupby("caso")[cols].mean().astype(float)
    p = simulate(["nula_psr"], 2000, n_boot, workers)["p"]
    d = simulate(["nula_delta"], 400, n_boot, workers)
    cal = {"psr_falsos_positivos_5%": float((p < 0.05).mean()), "psr_falsos_positivos_1%": float((p < 0.01).mean()),
           "psr_media_p": float(p.mean()), "delta_gana_2.5%": float(d["gana"].mean()),
           "delta_pierde_2.5%": float(d["pierde"].mean())}
    cal["cumple"] = bool(0.035 <= cal["psr_falsos_positivos_5%"] <= 0.065 and cal["delta_gana_2.5%"] <= 0.05)

    out = {"config": {"mundos": n_worlds, "n_boot": n_boot, "anos": YEARS, "N": N_GLOBAL, "semilla": SEED},
           "casos": t.to_dict("records"), "potencia": power.reset_index().to_dict("records"), "calibracion": cal}
    (reports_dir / "e039_known_answers.json").write_text(json.dumps(to_jsonable(out), indent=1, ensure_ascii=False), encoding="utf-8")
    pct = lambda x: f"{100 * x:.1f} %"
    L = ["# [039] Batería de respuesta conocida", "",
         f"{n_worlds} mundos simulados por caso, {YEARS} años diarios, N = {N_GLOBAL}. Porcentaje de mundos en que cada parte da el visto bueno.", "",
         "| Caso | Correcto | Integridad | DSR ≥ 0,95 | Último tercio > 0 | Aguanta desplome (solo opciones) | IC ΔSharpe > 0 | **Aceptada** | Límite | ¿Acierta? |", "|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        L.append(f"| {r['caso']} | {r['correcto']} | {pct(r['integridad'])} | {pct(r['dsr_ok'])} | {pct(r['tercio_ok'])} | {pct(r['desplome_ok']) if 'cola' in r['caso'] or 'prima' in r['caso'] else '—'} | {pct(r['ic_ok'])} | **{pct(r['acepta'])}** | "
                 f"{'≥' if r['correcto'] == 'aceptar' else '≤'} {pct(r['limite'])} | {'sí' if r['cumple'] else '**NO**'} |")
    L += ["", "## Potencia: ventaja real según su Sharpe neto verdadero", "",
          "| Sharpe verdadero | PSR ≥ 0,95 (equivale a N = 1) | DSR ≥ 0,95 (N = 124) | Último tercio > 0 | IC ΔSharpe > 0 | Aceptada |", "|---|---|---|---|---|---|"]
    for n, r in power.iterrows():
        L.append(f"| {n.split('_')[1]} | {pct(r['psr_ok'])} | {pct(r['dsr_ok'])} | {pct(r['tercio_ok'])} | {pct(r['ic_ok'])} | **{pct(r['acepta'])}** |")
    L += ["", "## Calibración bajo la nula", ""] + [f"- {k}: {v if isinstance(v, bool) else round(v, 4)}" for k, v in cal.items()]
    (reports_dir / "e039_known_answers.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))
    return 0
