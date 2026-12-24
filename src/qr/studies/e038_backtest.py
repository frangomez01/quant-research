"""[038] Fase 3: regla base del bull call spread en la muestra de desarrollo (2008-2018).

La comparación con las tres referencias, la rejilla y la validación son de la fase 4. Aquí solo se da
SPY comprado y mantenido como contexto.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from qr.backtest.metrics import summary
from qr.backtest.options_engine import Market, OptionsResult, Rules, open_sample, run_options
from qr.data.store import DATA_DIR
from qr.options.spy_eod import ROOT, load_config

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


def run(sample: str = "desarrollo", reports_dir: Path = REPORTS_DIR) -> dict:
    cfg = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
    mkt = load_market(cfg, sample)
    rules = Rules.from_config(cfg)
    base = run_options(mkt, rules)
    worse = json.loads(json.dumps(cfg))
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
         "liquidez_cagr": float((1 + base.rf.iloc[1:]).prod() ** (252 / (len(base.rf) - 1)) - 1),
         "fechas_de_entrada": base.months["resultado"].value_counts().to_dict(),
         "salidas": t.groupby("motivo")["pnl"].agg(["size", "sum", "mean"]).reset_index().to_dict("records"),
         "eventos": base.events["evento"].value_counts().to_dict(),
         "por_ano": y.reset_index(names="ano").to_dict("records")}
    (reports_dir / f"e038_backtest_{sample}.json").write_text(
        json.dumps(r, indent=1, ensure_ascii=False, default=float), encoding="utf-8")
    t.assign(strikes=t["strikes"].map(lambda k: "/".join(f"{x:g}" for x in k))).round(6).to_csv(
        reports_dir / f"e038_operaciones_{sample}.csv", index=False)
    return r | {"_res": base}
