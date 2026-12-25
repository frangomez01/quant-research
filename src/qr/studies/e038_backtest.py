"""[038] Fase 3: regla base del bull call spread en la muestra de desarrollo (2008-2018).

La comparación con las tres referencias, la rejilla y la validación son de la fase 4. Aquí solo se da
SPY comprado y mantenido como contexto.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from qr.backtest.engine import run_backtest
from qr.backtest.metrics import summary
from qr.backtest.options_engine import Market, OptionsResult, Rules, open_sample, run_options
from qr.data.store import DATA_DIR
from qr.options.spy_eod import ROOT, load_config
from qr.validation import bootstrap_sharpe_diff

REPORTS_DIR = DATA_DIR.parent / "reports"
CONFIG = ROOT / "config" / "bull_call_spread.yaml"
EXCHANGE_FEE = 0.55  # $ por contrato si además hay que pagar la tasa de la bolsa (caso adverso)


def load_market(cfg: dict, sample: str, max_dte: int = 60) -> Market:
    start, end = open_sample(cfg, sample)
    types = sorted({p["tipo"] for p in cfg["estrategia"]["patas"]})
    return Market.load(ROOT / load_config()["datos"]["salida"], start, end, types, max_dte)


def metrics(res: OptionsResult) -> dict:
    r, t = res.returns, res.trades
    s = summary(r, 252, rf=res.rf)
    m = (1 + r).groupby(r.index.to_period("M")).prod() - 1
    out = {k: s[k] for k in ("cagr", "vol", "sharpe", "sortino", "max_dd")}
    out |= {"peor_mes": float(m.min()), "peor_mes_fecha": str(m.idxmin()), "operaciones": len(t),
            "delta_media": float(res.delta.mean()), "dias_en_posicion": float((res.delta != 0).mean()),
            "capital_final": float(res.equity.iloc[-1])}
    if len(t):
        win = t["pnl"] > 0
        out |= {"aciertos": float(win.mean()), "ganancia_media": float(t.loc[win, "pnl"].mean()),
                "perdida_media": float(t.loc[~win, "pnl"].mean()), "pnl_total": float(t["pnl"].sum()),
                "retorno_riesgo_medio": float(t["retorno_riesgo"].mean()),
                "retorno_riesgo_ee": float(t["retorno_riesgo"].std(ddof=1) / np.sqrt(len(t)))}
    return out


def spread_cost(t: pd.DataFrame, mult: int = 100) -> dict:
    """Lo que cuestan horquilla y comisiones en las mismas operaciones, en $ y sobre el riesgo."""
    q = mult * t["contratos"]
    cross = q * ((t["debito"] - t["debito_medio"]) + (t["valor_salida_medio"] - t["valor_salida"]))
    fees = t["costes_entrada"] + t["costes_salida"]
    return {"horquilla_usd": float(cross.sum()), "comisiones_usd": float(fees.sum()),
            "horquilla_sobre_riesgo": float((cross / t["riesgo"]).mean()),
            "comisiones_sobre_riesgo": float((fees / t["riesgo"]).mean()),
            "pnl_bruto_a_medio": float(t["pnl"].sum() + cross.sum() + fees.sum())}


def buy_and_hold(mkt: Market, rf: pd.Series) -> dict:
    r = mkt.und["adj_close"].pct_change().iloc[1:]
    s = summary(r, 252, rf=rf)
    m = (1 + r).groupby(r.index.to_period("M")).prod() - 1
    return {k: s[k] for k in ("cagr", "vol", "sharpe", "sortino", "max_dd")} | {"peor_mes": float(m.min())}


def same_delta_returns(res: OptionsResult, mkt: Market, cost_bps: float = 3.0) -> dict[str, pd.Series]:
    """Retornos de SPY con la delta media de la regla (reajustado cada mes) y con su delta de la víspera."""
    px = mkt.und[["adj_close"]].rename(columns={"adj_close": "SPY"})
    first = px.index.to_series().dt.month.diff().ne(0)
    w = float(res.delta.mean())
    tg = pd.DataFrame({"SPY": np.where(first, w, np.nan)}, index=px.index)
    fixed = run_backtest(px, tg, cost_bps, rf_annual=None, delay=0)
    # el motor de opciones remunera la liquidez con res.rf: se usa la misma serie, no la del motor de pesos
    ref = fixed.returns + (1 - fixed.weights["SPY"].shift(1).fillna(w)) * res.rf.iloc[1:]
    daily = res.delta.ffill().shift(1).iloc[1:]
    dyn = daily * px["SPY"].pct_change().iloc[1:] + (1 - daily) * res.rf.iloc[1:]
    return {"delta_media_fija": ref, "delta_diaria": dyn}


def versus_same_delta(res: OptionsResult, mkt: Market, cost_bps: float = 3.0, n_boot: int = 10_000) -> dict:
    """La regla frente a SPY con su misma delta media y el resto en liquidez, reajustado cada mes.

    La delta media se conoce solo al final: no es una estrategia, es la referencia que quita la exposición
    al mercado. `delta_diaria` usa la delta de la víspera de cada día y separa además cuándo estuvo expuesta.
    """
    out = {"delta_media": float(res.delta.mean())}
    for name, r in same_delta_returns(res, mkt, cost_bps).items():
        s = summary(r, 252, rf=res.rf)
        m = (1 + r).groupby(r.index.to_period("M")).prod() - 1
        ex_a, ex_b = res.returns - res.rf.iloc[1:], r - res.rf.iloc[1:]
        d = ex_a - ex_b
        out[name] = {k: s[k] for k in ("cagr", "vol", "sharpe", "sortino", "max_dd")} | {
            "peor_mes": float(m.min()), "delta_sharpe": bootstrap_sharpe_diff(ex_a, ex_b, n_boot=n_boot),
            "diferencia_anual": float(252 * d.mean()), "correlacion": float(ex_a.corr(ex_b))}
    return out


def _p(x: float, d: int = 1) -> str:
    return f"{100 * x:.{d}f} %".replace(".", ",").replace("-", "−")


def _n(x: float, d: int = 2) -> str:
    return f"{x:,.{d}f}".translate(str.maketrans(",.-", ".,−"))


def to_markdown(r: dict, sample: str) -> str:
    cols = {"Regla base": r["base"], "A precio medio": r["a_precio_medio"], "Con tasas de bolsa": r["con_tasas_de_bolsa"],
            "SPY con dividendos": r["spy"], "SPY a la misma delta media": r["misma_delta"]["delta_media_fija"],
            "SPY a la delta de cada día": r["misma_delta"]["delta_diaria"]}
    rows = [("CAGR", "cagr", _p), ("Volatilidad", "vol", _p), ("Sharpe", "sharpe", _n), ("Sortino", "sortino", _n),
            ("Caída máxima", "max_dd", _p), ("Peor mes", "peor_mes", _p), ("Operaciones", "operaciones", lambda x: str(x)),
            ("Aciertos", "aciertos", _p), ("Ganancia media ($)", "ganancia_media", lambda x: _n(x, 0)),
            ("Pérdida media ($)", "perdida_media", lambda x: _n(x, 0)), ("Resultado total ($)", "pnl_total", lambda x: _n(x, 0)),
            ("Delta media sobre el capital", "delta_media", _n)]
    c = r["costes"]
    L = [f"# [038] Fase 3: regla base, {sample} ({r['muestra'][0]} a {r['muestra'][1]})", "",
         "Generado por `scripts/e038_backtest.py`. Reglas en `config/bull_call_spread.yaml` y pre-registro en el RESEARCH_LOG.",
         "", "| | " + " | ".join(cols) + " |", "|" + "---|" * (len(cols) + 1)]
    L += ["| " + name + " | " + " | ".join(f(v[k]) if k in v else "—" for v in cols.values()) + " |" for name, k, f in rows]
    L += ["", f"Solo liquidez: CAGR {_p(r['liquidez_cagr'], 2)}. «Con tasas de bolsa» añade {_n(EXCHANGE_FEE)} $ por contrato.", "",
          "## Costes, en las mismas operaciones", "",
          "| Concepto | $ | Media sobre el riesgo |", "|---|---|---|",
          f"| Resultado bruto a precio medio | {_n(c['pnl_bruto_a_medio'], 0)} | |",
          f"| Horquilla | −{_n(c['horquilla_usd'], 0)} | {_p(c['horquilla_sobre_riesgo'])} |",
          f"| Comisiones y tasas | −{_n(c['comisiones_usd'], 0)} | {_p(c['comisiones_sobre_riesgo'])} |",
          f"| Resultado neto | {_n(r['base']['pnl_total'], 0)} | {_p(r['base']['retorno_riesgo_medio'])} |", "",
          "## Por año", "", "Las operaciones se asignan al año de la señal; el retorno es el de la cuenta, con intereses.", "",
          "| Año | Operaciones | Aciertos | Resultado ($) | Retorno |", "|---|---|---|---|---|"]
    L += [f"| {y['ano']} | {y['operaciones']:.0f} | {_p(y['aciertos'], 0)} | {_n(y['pnl'], 0)} | {_p(y['retorno'])} |"
          for y in r["por_ano"]]
    L += ["", "## Salidas", "", "| Motivo | Operaciones | Resultado ($) | Media ($) |", "|---|---|---|---|"]
    L += [f"| {x['motivo']} | {x['size']} | {_n(x['sum'], 0)} | {_n(x['mean'], 0)} |" for x in r["salidas"]]
    L += ["", "## Fechas de entrada e incidencias", "", "| Resultado | Veces |", "|---|---|"]
    L += [f"| {k} | {v} |" for k, v in {**r["fechas_de_entrada"], **r["eventos"]}.items()]
    return "\n".join(L) + "\n"


def run(sample: str = "desarrollo", reports_dir: Path = REPORTS_DIR) -> dict:
    cfg = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
    mkt = load_market(cfg, sample)
    rules = Rules.from_config(cfg)
    base = run_options(mkt, rules)
    worse = copy.deepcopy(cfg)
    worse["costes"]["tasas_por_contrato"] += EXCHANGE_FEE
    t = base.trades
    y = t.groupby(t["senal"].dt.year)["pnl"].agg(["size", "sum", lambda x: (x > 0).mean()])
    y.columns = ["operaciones", "pnl", "aciertos"]
    ret = (1 + base.returns).groupby(base.returns.index.year).prod() - 1
    y = y.reindex(ret.index).assign(retorno=ret)
    y["operaciones"] = y["operaciones"].fillna(0)
    r = {"muestra": [str(mkt.days[0].date()), str(mkt.days[-1].date())], "base": metrics(base),
         "a_precio_medio": metrics(run_options(mkt, Rules.from_config(cfg, price="medio"))),
         "con_tasas_de_bolsa": metrics(run_options(mkt, Rules.from_config(worse))),
         "costes": spread_cost(t), "spy": buy_and_hold(mkt, base.rf),
         "misma_delta": versus_same_delta(base, mkt),
         "liquidez_cagr": float((1 + base.rf.iloc[1:]).prod() ** (252 / (len(base.rf) - 1)) - 1),
         "fechas_de_entrada": base.months["resultado"].value_counts().to_dict(),
         "salidas": t.groupby("motivo")["pnl"].agg(["size", "sum", "mean"]).reset_index().to_dict("records"),
         "eventos": base.events["evento"].value_counts().to_dict(),
         "por_ano": y.reset_index(names="ano").to_dict("records")}
    (reports_dir / f"e038_backtest_{sample}.json").write_text(
        json.dumps(r, indent=1, ensure_ascii=False, default=float), encoding="utf-8")
    (reports_dir / f"e038_backtest_{sample}.md").write_text(to_markdown(r, sample), encoding="utf-8")
    num = t.select_dtypes("number").columns
    names = t["strikes"].map(lambda k: "/".join(f"{x:g}" for x in k))
    t.assign(**t[num].round(6), strikes=names).to_csv(reports_dir / f"e038_operaciones_{sample}.csv", index=False)
    return r | {"_res": base}
