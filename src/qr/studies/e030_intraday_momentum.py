"""[030] Momentum intradía del mercado en SPY (RESEARCH_LOG [030]). Salida: reports/e030_intraday_momentum.{json,md}."""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from qr.broker.intraday import load_chunks
from qr.data.store import ROOT
from qr.replication import data as rd
from qr.replication.report import period_report
from qr.strategies.intraday_momentum import intraday_momentum_trades, session_table
from qr.validation.report import to_jsonable

N_TRIALS = 51
N_BOOT = 2000
BPS = 1.5
REPORTS = ROOT / "reports"


def _row(r: dict) -> dict:
    s, b = r["strategy"], r["buy_hold"]
    return {"start": s["start"], "end": s["end"], "sharpe": s["sharpe"], "bh_sharpe": b["sharpe"], "cagr": s["cagr"],
            "vol": s["vol"], "max_dd": s["max_dd"], "win_rate": s.get("win_rate"), "profit_factor": s.get("profit_factor"),
            "avg_trade_bps": 1e4 * s["avg_trade"] if "avg_trade" in s else np.nan, "n_trades": s.get("n_trades", 0)}


def run() -> int:
    b30 = load_chunks("SPY_TRADES_30m")
    b30 = b30[b30.index < pd.Timestamp("2024-01-01", tz="UTC")]
    daily = rd.load_bars("SPY")
    rf_d = rd.rf_daily(rd.load_rf(), daily.index)
    first = session_table(b30).dropna(subset=["r1"]).index.min()
    periods = {"pre_publicacion": (str(first.date()), "2013-12-31"), "post_publicacion": ("2014-01-01", "2023-12-31"),
               "completo": (str(first.date()), "2023-12-31")}
    st = session_table(b30).dropna(subset=["r1", "r13"])
    res: dict = {"bars_from": str(b30.index.min()), "sessions": int(len(st))}
    rng = (daily["high"] / daily["low"] - 1).shift(1).reindex(st.index)      # rango del día anterior
    high_vol = st.index[rng > rng.expanding(250).quantile(2 / 3)]
    for key, lo in (("030a", False), ("030b", True)):
        tr = intraday_momentum_trades(b30, long_only=lo)
        tr = tr[tr["entry_date"].isin(daily.index)].reset_index(drop=True)
        out: dict = {}
        for mult in (0, 1, 2, 3):
            out[f"x{mult}"] = {p: _row(period_report(tr, daily, rf_d, BPS * mult, a, b)) for p, (a, b) in periods.items()}
        full = period_report(tr, daily, rf_d, BPS, *periods["completo"], n_trials=N_TRIALS, n_boot=N_BOOT)
        out["dsr"], out["delta_sharpe_vs_bh"] = full["dsr"], full["delta_sharpe_vs_bh"]
        trv = tr[tr["entry_date"].isin(high_vol)]
        out["diag_high_vol"] = {p: _row(period_report(trv, daily, rf_d, BPS, a, b)) for p, (a, b) in periods.items()}
        x1, x2 = out["x1"], out["x2"]
        out["checks"] = {
            "DSR ≥ 0,95": out["dsr"] >= 0.95,
            "IC95% ΔSharpe > 0": out["delta_sharpe_vs_bh"]["ci_low"] > 0,
            "Sharpe > B&H pre-publicación": x1["pre_publicacion"]["sharpe"] > x1["pre_publicacion"]["bh_sharpe"],
            "Sharpe > B&H post-publicación": x1["post_publicacion"]["sharpe"] > x1["post_publicacion"]["bh_sharpe"],
            "retorno medio > 0 con costes ×2": x2["completo"]["avg_trade_bps"] > 0,
        }
        out["passes"] = all(out["checks"].values())
        res[key] = out
    r2 = {}
    for p, (a, b) in periods.items():
        x = st.loc[a:b]
        c = np.corrcoef(x["r1"], x["r13"])[0, 1]
        r2[p] = {"r2": float(c ** 2), "corr": float(c), "n": int(len(x))}
    res["r13_on_r1"] = r2
    (REPORTS / "e030_intraday_momentum.json").write_text(json.dumps(to_jsonable(res), indent=2, ensure_ascii=False), encoding="utf-8")
    L = ["# [030] Momentum intradía en SPY", "", f"Barras de 30 min de IBKR desde {res['bars_from']}; costes base {BPS} pb por lado.", ""]
    for key in ("030a", "030b"):
        o = res[key]
        L += [f"## {key} ({'solo largos' if key == '030b' else 'largo/corto'})", "",
              "| Costes | Periodo | Sharpe (B&H) | CAGR | Vol | MaxDD | WR | PF | pb/op | Ops |", "|---|---|---|---|---|---|---|---|---|---|"]
        for m in ("x0", "x1", "x2", "x3"):
            for p, v in o[m].items():
                L.append(f"| {m} | {p} {v['start'][:4]}-{v['end'][:4]} | {v['sharpe']:.2f} ({v['bh_sharpe']:.2f}) | {v['cagr']:.1%} | {v['vol']:.1%} | "
                         f"{v['max_dd']:.0%} | {v['win_rate']:.0%} | {v['profit_factor']:.2f} | {v['avg_trade_bps']:.2f} | {v['n_trades']} |")
        d = o["delta_sharpe_vs_bh"]
        L += ["", f"- ΔSharpe (x1, completo) {d['diff']:+.2f} [{d['ci_low']:+.2f}, {d['ci_high']:+.2f}]; DSR N={N_TRIALS}: {o['dsr']:.2f}.",
              "- Diagnóstico, días de volatilidad alta (x1): " + "; ".join(
                  f"{p} Sharpe {v['sharpe']:.2f}, {v['avg_trade_bps']:.2f} pb/op, {v['n_trades']} ops" for p, v in o["diag_high_vol"].items()) + ".",
              "- Criterios: " + "; ".join(f"{k} {'sí' if ok else 'NO'}" for k, ok in o["checks"].items()) + f". **{'PASA' if o['passes'] else 'NO PASA'}**.", ""]
    L.append("Regresión r13 ~ r1: " + "; ".join(f"{p} corr {v['corr']:+.3f}, R² {v['r2']:.3f} (n={v['n']})" for p, v in r2.items()) + ".")
    (REPORTS / "e030_intraday_momentum.md").write_text("\n".join(L), encoding="utf-8")
    for key in ("030a", "030b"):
        print(key, "PASA" if res[key]["passes"] else "NO PASA", res[key]["checks"])
    return 0
