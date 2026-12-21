"""[031] Deriva nocturna en SPY y QQQ (RESEARCH_LOG [031]). Salida: reports/e031_overnight.json y .md."""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from qr.data.store import ROOT
from qr.replication import data as rd
from qr.replication.report import period_report
from qr.strategies.overnight import night_day_split, overnight_trades
from qr.validation.report import to_jsonable

N_TRIALS = 49
N_BOOT = 2000
BPS = 1.5
PERIODS = {"previo": (None, "2015-12-31"), "reciente": ("2016-01-01", "2023-12-31"), "completo": (None, "2023-12-31")}
REPORTS = ROOT / "reports"


def _row(r: dict) -> dict:
    s, b = r["strategy"], r["buy_hold"]
    return {"start": s["start"], "end": s["end"], "sharpe": s["sharpe"], "bh_sharpe": b["sharpe"], "cagr": s["cagr"],
            "bh_cagr": b["cagr"], "vol": s["vol"], "bh_vol": b["vol"], "max_dd": s["max_dd"], "bh_max_dd": b["max_dd"],
            "win_rate": s["win_rate"], "profit_factor": s["profit_factor"], "avg_trade_bps": 1e4 * s["avg_trade"],
            "n_trades": s["n_trades"]}


def study(ticker: str) -> dict:
    bars = rd.load_bars(ticker)
    rf_d = rd.rf_daily(rd.load_rf(), bars.index)
    tr = overnight_trades(bars)
    out: dict = {"ticker": ticker}
    for mult in (0, 1, 2, 3):
        out[f"x{mult}"] = {p: _row(period_report(tr, bars, rf_d, BPS * mult, a, b)) for p, (a, b) in PERIODS.items()}
    full = period_report(tr, bars, rf_d, BPS, *PERIODS["completo"], n_trials=N_TRIALS, n_boot=N_BOOT)
    out["dsr"] = full["dsr"]
    out["delta_sharpe_vs_bh"] = full["delta_sharpe_vs_bh"]
    nd = night_day_split(bars).loc[:PERIODS["completo"][1]]
    dec = nd.groupby((nd.index.year // 10) * 10).apply(lambda g: pd.Series({
        "night_ann": float(np.expm1(np.log1p(g["night"]).sum() * 252 / len(g))),
        "day_ann": float(np.expm1(np.log1p(g["day"]).sum() * 252 / len(g)))}))
    out["night_day_by_decade"] = {int(k): v.to_dict() for k, v in dec.iterrows()}
    x1, x2 = out["x1"], out["x2"]
    checks = {
        "DSR ≥ 0,95": out["dsr"] >= 0.95,
        "IC95% ΔSharpe > 0": out["delta_sharpe_vs_bh"]["ci_low"] > 0,
        "Sharpe > B&H 1993-2015": x1["previo"]["sharpe"] > x1["previo"]["bh_sharpe"],
        "Sharpe > B&H 2016-2023": x1["reciente"]["sharpe"] > x1["reciente"]["bh_sharpe"],
        "retorno medio > 0 con costes ×2": x2["completo"]["avg_trade_bps"] > 0,
    }
    out["checks"] = checks
    out["passes"] = all(checks.values())
    return out


def markdown(res: dict) -> str:
    L = ["# [031] Deriva nocturna (cierre → apertura)", "", f"Costes base {BPS} pb por lado. Sharpe en exceso sobre T-bill.", ""]
    for k, r in res.items():
        L += [f"## {k} ({r['ticker']})", "", "| Costes | Periodo | Sharpe (B&H) | CAGR (B&H) | Vol (B&H) | MaxDD (B&H) | WR | PF | pb/op |",
              "|---|---|---|---|---|---|---|---|---|"]
        for m in ("x0", "x1", "x2", "x3"):
            for p, v in r[m].items():
                L.append(f"| {m} | {p} {v['start'][:4]}-{v['end'][:4]} | {v['sharpe']:.2f} ({v['bh_sharpe']:.2f}) | {v['cagr']:.1%} ({v['bh_cagr']:.1%}) | "
                         f"{v['vol']:.1%} ({v['bh_vol']:.1%}) | {v['max_dd']:.0%} ({v['bh_max_dd']:.0%}) | {v['win_rate']:.0%} | {v['profit_factor']:.2f} | {v['avg_trade_bps']:.2f} |")
        d = r["delta_sharpe_vs_bh"]
        L += ["", f"- ΔSharpe vs B&H (x1, completo): {d['diff']:+.2f} [{d['ci_low']:+.2f}, {d['ci_high']:+.2f}]; DSR N={N_TRIALS}: {r['dsr']:.2f}.",
              "- Noche / día anualizados por década: " + "; ".join(f"{dec}s {v['night_ann']:+.1%} / {v['day_ann']:+.1%}"
                                                              for dec, v in r["night_day_by_decade"].items()) + ".",
              "- Criterios: " + "; ".join(f"{k} {'sí' if ok else 'NO'}" for k, ok in r["checks"].items())
              + f". **{'PASA' if r['passes'] else 'NO PASA'}**.", ""]
    return "\n".join(L)


def run() -> int:
    res = {"031a": study("SPY"), "031b": study("QQQ")}
    (REPORTS / "e031_overnight.json").write_text(json.dumps(to_jsonable(res), indent=2, ensure_ascii=False), encoding="utf-8")
    (REPORTS / "e031_overnight.md").write_text(markdown(res), encoding="utf-8")
    for k, r in res.items():
        print(k, "PASA" if r["passes"] else "NO PASA", r["checks"])
    return 0
