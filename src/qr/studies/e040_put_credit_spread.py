"""[040] Put credit spread mensual en SPY: regla fijada, muestra de desarrollo y veredicto.

El criterio está en el RESEARCH_LOG [040] y se fijó antes de calcular nada. Reutiliza el motor y las
referencias de [038].
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from qr.backtest.metrics import sharpe
from qr.backtest.options_engine import Market, OptionsResult, Rules, run_options
from qr.options.spy_eod import ROOT
from qr.studies.e038_backtest import (
    REPORTS_DIR,
    _n,
    _p,
    buy_and_hold,
    load_market,
    metrics,
    same_delta_returns,
    spread_cost,
    versus_same_delta,
)
from qr.validation.bootstrap import stationary_indices
from qr.validation.stats import dsr

CONFIG = ROOT / "config" / "put_credit_spread.yaml"
N_TRIALS = 126


def cvar_monthly(r: pd.Series, q: float = 0.05) -> float:
    """Media del 5 % de peores meses (al menos uno)."""
    m = (1 + r).groupby(r.index.to_period("M")).prod() - 1
    return float(m.nsmallest(max(1, int(np.ceil(q * len(m))))).mean())


def last_third_sharpe(r: pd.Series, rf: pd.Series) -> float:
    k = len(r) - len(r) // 3
    return float(sharpe(r.iloc[k:], rf=rf.reindex(r.index).iloc[k:]))


def crash_day(res: OptionsResult) -> tuple[pd.Timestamp, float]:
    """Sesión mediana entre las que hay posición abierta desde la víspera, y su pérdida máxima sobre el capital."""
    t, ix = res.trades, res.returns.index
    held = [(d, j) for j, (a, b) in enumerate(zip(t["entrada"], t["salida"], strict=True)) for d in ix[(ix > a) & (ix <= b)]]
    d, j = held[len(held) // 2]
    return d, float(t["riesgo"].iloc[j] / t["capital"].iloc[j])


def with_shock(r: pd.Series, d: pd.Timestamp, value: float) -> pd.Series:
    out = r.copy()
    out[d] = value
    return out


def verdict(res: OptionsResult, mkt: Market, shock: float) -> dict:
    """Las cinco condiciones del desarrollo. Pasa solo si se cumplen todas."""
    r, rf = res.returns, res.rf.iloc[1:]
    ref = same_delta_returns(res, mkt)
    a, b = ref["delta_media_fija"], ref["delta_diaria"]
    ex, ex_a = r - rf, a - rf
    a_vol = rf + ex_a * ex.std() / ex_a.std()
    diff = (ex - (b - rf)).dropna().to_numpy()
    sims = 252 * diff[stationary_indices(len(diff), 5000, 20.0, 0)].mean(axis=1)
    d, loss = crash_day(res)
    w = float(res.delta.mean())
    sa, sb = sharpe(with_shock(r, d, -loss), rf=rf), sharpe(with_shock(a, d, -shock * w), rf=rf)
    v = {"sharpe": [float(sharpe(r, rf=rf)), float(sharpe(a, rf=rf))],
         "exceso_delta_diaria": [float(252 * diff.mean()), 0.0],
         "cvar5_mensual": [cvar_monthly(r), cvar_monthly(a_vol)],
         "sharpe_ultimo_tercio": [last_third_sharpe(r, res.rf), 0.0],
         "sharpe_con_desplome": [float(sa), float(sb)]}
    ok = {k: bool(x >= y if k == "cvar5_mensual" else x > y) for k, (x, y) in v.items()}
    return {"condiciones": v, "cumple": ok, "pasa": all(ok.values()),
            "exceso_ic95": [float(x) for x in np.percentile(sims, [2.5, 97.5])],
            "desplome": {"dia": str(d.date()), "perdida_regla": loss, "perdida_referencia": shock * w},
            "ultimo_tercio_desde": str(r.index[len(r) - len(r) // 3].date()),
            "dsr": float(dsr(ex, N_TRIALS))}


NAMES = {"sharpe": "Sharpe mayor que SPY con su delta media", "exceso_delta_diaria": "Retorno anual sobre SPY con su delta diaria > 0",
         "cvar5_mensual": "Media del 5 % de peores meses, no peor que SPY a igual volatilidad",
         "sharpe_ultimo_tercio": "Sharpe del último tercio > 0", "sharpe_con_desplome": "Sharpe con desplome, mayor que el de SPY con el mismo desplome"}


def to_markdown(r: dict, sample: str) -> str:
    v, sd, c = r["veredicto"], r["misma_delta"], r["costes"]
    cols = {"Regla": r["base"], "A precio medio": r["a_precio_medio"], "SPY, su delta media": sd["delta_media_fija"],
            "SPY, su delta diaria": sd["delta_diaria"], "SPY": r["spy"]}
    rows = [("CAGR", "cagr", _p), ("Volatilidad", "vol", _p), ("Sharpe", "sharpe", _n), ("Sortino", "sortino", _n),
            ("Caída máxima", "max_dd", _p), ("Peor mes", "peor_mes", _p), ("Operaciones", "operaciones", str),
            ("Aciertos", "aciertos", _p), ("Ganancia media ($)", "ganancia_media", lambda x: _n(x, 0)),
            ("Pérdida media ($)", "perdida_media", lambda x: _n(x, 0)), ("Resultado total ($)", "pnl_total", lambda x: _n(x, 0))]
    L = [f"# [040] Put credit spread en SPY: {sample} ({r['muestra'][0]} a {r['muestra'][1]})", "",
         "Generado por `scripts/e040_put_credit_spread.py`. Reglas en `config/put_credit_spread.yaml`; criterio en el RESEARCH_LOG.", "",
         f"**{'PASA' if v['pasa'] else 'NO PASA'}: cumple {sum(v['cumple'].values())} de {len(v['cumple'])} condiciones.**", "",
         "| Condición | Regla | Umbral | |", "|---|---|---|---|"]
    for k, (x, y) in v["condiciones"].items():
        f = _p if k in ("exceso_delta_diaria", "cvar5_mensual") else _n
        L.append(f"| {NAMES[k]} | {f(x)} | {f(y)} | {'sí' if v['cumple'][k] else '**no**'} |")
    lo, hi = v["exceso_ic95"]
    L += ["", (f"IC95 % del exceso anual sobre la delta diaria: [{_p(lo)}; {_p(hi)}]. DSR con {N_TRIALS} pruebas: {_n(v['dsr'])}. "
          f"Último tercio desde {v['ultimo_tercio_desde']}. Desplome del {_p(r['desplome'], 0)} impuesto el {v['desplome']['dia']}: "
          f"la regla pierde {_p(v['desplome']['perdida_regla'])} y la referencia {_p(v['desplome']['perdida_referencia'])}."), "",
          "| | " + " | ".join(cols) + " |", "|" + "---|" * (len(cols) + 1)]
    L += ["| " + n + " | " + " | ".join(f(x[k]) if k in x else "—" for x in cols.values()) + " |" for n, k, f in rows]
    L += ["", f"Delta media sobre el capital: {_n(sd['delta_media'], 3)}. Solo liquidez: CAGR {_p(r['liquidez_cagr'], 2)}.", "",
          "## Costes, en las mismas operaciones", "", "| Concepto | $ | Media sobre el riesgo |", "|---|---|---|",
          f"| Resultado bruto a precio medio | {_n(c['pnl_bruto_a_medio'], 0)} | |",
          f"| Horquilla | −{_n(c['horquilla_usd'], 0)} | {_p(c['horquilla_sobre_riesgo'], 2)} |",
          f"| Comisiones y tasas | −{_n(c['comisiones_usd'], 0)} | {_p(c['comisiones_sobre_riesgo'], 2)} |",
          (f"| Resultado neto | {_n(r['base']['pnl_total'], 0)} | {_p(r['base']['retorno_riesgo_medio'], 2)} "
          f"(error estándar {_p(r['base']['retorno_riesgo_ee'], 2)}) |"), "",
          "## Por año", "", "| Año | Operaciones | Aciertos | Resultado ($) | Retorno | SPY, su delta diaria |", "|---|---|---|---|---|---|"]
    L += [f"| {y['ano']} | {y['operaciones']:.0f} | {_p(y['aciertos'], 0)} | {_n(y['pnl'], 0)} | {_p(y['retorno'])} | {_p(y['ref'])} |"
          for y in r["por_ano"]]
    L += ["", "## Incidencias", "", "| Resultado | Veces |", "|---|---|"]
    L += [f"| {k} | {n} |" for k, n in {**r["entradas"], **{f"salida: {k}": n for k, n in r["salidas"].items()}, **r["eventos"]}.items()]
    return "\n".join(L) + "\n"


def run(sample: str = "desarrollo", reports_dir: Path = REPORTS_DIR) -> dict:
    cfg = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
    mkt = load_market(cfg, sample)
    res = run_options(mkt, Rules.from_config(cfg))
    t, ref = res.trades, same_delta_returns(res, mkt)["delta_diaria"]
    y = t.groupby(t["entrada"].dt.year)["pnl"].agg(["size", "sum", lambda x: (x > 0).mean()])
    y.columns = ["operaciones", "pnl", "aciertos"]
    ret, rr = ((1 + x).groupby(x.index.year).prod() - 1 for x in (res.returns, ref))
    y = y.reindex(ret.index).assign(retorno=ret, ref=rr)
    shock = cfg["estres"]["caida_spy"]
    out = {"muestra": [str(mkt.days[0].date()), str(mkt.days[-1].date())], "desplome": shock,
           "veredicto": verdict(res, mkt, shock), "base": metrics(res),
           "a_precio_medio": metrics(run_options(mkt, Rules.from_config(cfg, price="medio"))),
           "misma_delta": versus_same_delta(res, mkt), "costes": spread_cost(t), "spy": buy_and_hold(mkt, res.rf),
           "liquidez_cagr": float((1 + res.rf.iloc[1:]).prod() ** (252 / (len(res.rf) - 1)) - 1),
           "entradas": res.months["resultado"].value_counts().to_dict(), "salidas": t["motivo"].value_counts().to_dict(),
           "eventos": res.events["evento"].value_counts().to_dict(), "dias_sin_delta": int(res.delta.isna().sum()),
           "por_ano": y.reset_index(names="ano").to_dict("records")}
    (reports_dir / f"e040_{sample}.json").write_text(json.dumps(out, indent=1, ensure_ascii=False, default=float), encoding="utf-8")
    (reports_dir / f"e040_{sample}.md").write_text(to_markdown(out, sample), encoding="utf-8")
    num = t.select_dtypes("number").columns
    t.assign(**t[num].round(6), strikes=t["strikes"].map(lambda k: "/".join(f"{x:g}" for x in k))).to_csv(
        reports_dir / f"e040_operaciones_{sample}.csv", index=False)
    return out | {"_res": res, "_mkt": mkt}
