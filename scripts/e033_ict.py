"""[033] Fase 3: evaluación de ICT bias + SMT + IFVG con los CFD de IBKR.

Uso:  python scripts/e033_ict.py                  # 80% de desarrollo
      python scripts/e033_ict.py --open-holdout   # UNA sola vez, con el visto bueno de fran
Salida: reports/e033_dev.json (o e033_holdout.json); data/processed/e033/ con las operaciones y
        10 gráficos al azar (precios de IBKR: no se suben al repo público).
"""
from __future__ import annotations

import argparse
import json
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from qr.broker.index_history import load
from qr.data.store import DATA_DIR, ROOT
from qr.data.yahoo_intraday import YAHOO_1M
from qr.strategies.ict_smt_ifvg import NY, align, entries, find_setups
from qr.studies.e033_ict import (
    Costs,
    buy_and_hold,
    evaluate,
    prepare,
    summarize,
    variant,
    verdict,
)

OUT = DATA_DIR / "processed" / "e033"
N_GLOBAL = 102   # 72 pruebas hasta [035] + las 30 de [033]


def candles(ax, d: pd.DataFrame) -> None:
    x = range(len(d))
    col = ["#2a7f62" if c >= o else "#b5443c" for o, c in zip(d["open"], d["close"], strict=True)]
    ax.vlines(x, d["low"], d["high"], color=col, lw=0.8)
    ax.bar(x, (d["close"] - d["open"]).abs().clip(lower=0.05), bottom=d[["open", "close"]].min(axis=1), color=col, width=0.7)


def draw(t: pd.Series, s: pd.Series, nq: pd.DataFrame, es: pd.DataFrame, path) -> None:
    end = t["t_fill"] + pd.Timedelta(minutes=int(t["exit_minute"] - t["entry_minute"]))
    a = min(s["t_pivot"], s["t_fvg"]) - pd.Timedelta(minutes=15)
    b = min(end, t["t_fill"] + pd.Timedelta(minutes=90)) + pd.Timedelta(minutes=8)
    q, e = nq.loc[a:b], es.loc[a:b]
    pos = {k: q.index.get_indexer([s[k]])[0] for k in ("t_pivot", "t_pierce", "t_known", "t_fvg", "t_inversion", "t_fill")}
    fig, (ax, ax2) = plt.subplots(2, 1, figsize=(13, 9), sharex=True, height_ratios=[3, 1.4], layout="constrained")
    candles(ax, q)
    candles(ax2, e)
    i = pos["t_fvg"]
    lo, hi = (q["high"].iloc[i], q["low"].iloc[i - 2]) if t["side"] > 0 else (q["high"].iloc[i - 2], q["low"].iloc[i])
    ax.fill_between([i - 2, pos["t_inversion"]], lo, hi, color="#e0a030", alpha=0.3, label="FVG")
    for y, c, lab in ((t["entry"], "#1f5fa8", "entrada"), (t["stop"], "#b5443c", "stop"), (t["target"], "#2a7f62", "objetivo")):
        ax.hlines(y, pos["t_fill"], len(q) - 1, color=c, lw=1.4, label=f"{lab} {y:.2f}")
    piv = q.loc[s["t_pivot"], "low" if t["side"] > 0 else "high"]
    ax.hlines(piv, pos["t_pivot"], pos["t_pierce"], color="black", ls="--", lw=1, label="pivote NQ")
    for k, c in (("t_pierce", "#7a4fa3"), ("t_known", "#999999"), ("t_inversion", "#e0a030"), ("t_fill", "#1f5fa8")):
        for z in (ax, ax2):
            z.axvline(pos[k], color=c, lw=0.8, ls=":")
        ax.annotate(k[2:].replace("pierce", "perfora").replace("known", "SMT conocida").replace("inversion", "inversión")
                    .replace("fill", "entra"), (pos[k], 1.0), xycoords=("data", "axes fraction"), rotation=35, fontsize=8, color=c)
    if end <= q.index[-1]:
        ax.plot(q.index.get_indexer([end])[0], t["exit"], "kx", ms=9, label=f"salida: {t['reason']}")
    ax.set_ylabel("NQ")
    ax2.set_ylabel("ES")
    ax.legend(fontsize=8, loc="best")
    step = max(1, len(q) // 12)
    ax2.set_xticks(range(0, len(q), step), [f"{x:%H:%M}" for x in q.index[::step].tz_convert(NY)])
    fig.suptitle(f"{t['session']:%Y-%m-%d} · {'largo' if t['side'] > 0 else 'corto'} · {t['R_net']:+.2f} R neto", x=0.02, ha="left")
    fig.savefig(path, dpi=110)
    plt.close(fig)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--open-holdout", action="store_true")
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    dy = pd.read_parquet(YAHOO_1M.parent / "nq_es_daily.parquet")
    daily = dy[dy["ticker"] == "NQ=F"].set_index("date")["close"]
    nq, es = load("CFD_NQ_MIDPOINT"), load("CFD_ES_MIDPOINT")
    dev_path, hold_path = ROOT / "reports" / "e033_dev.json", ROOT / "reports" / "e033_holdout.json"
    if a.open_holdout:
        if hold_path.exists():
            print("El holdout ya se usó. No se repite.")
            return 1
        dev = json.loads(dev_path.read_text(encoding="utf-8"))
        d = prepare(nq, es, daily, "holdout")
        t = variant(d)
        rep = {"desde": str(d.sessions[0].date()), "hasta": str(d.sessions[-1].date()), "sesiones": len(d.sessions),
               "base": summarize(t, d.sessions, Costs()), "buy_and_hold": buy_and_hold(daily, d.sessions)}
        rep["veredicto"], rep["criterios"] = verdict(dev, rep)
        t.to_csv(OUT / "holdout_trades.csv", index=False)
        hold_path.write_text(json.dumps(rep, indent=1, ensure_ascii=False), encoding="utf-8")
        print(json.dumps(rep, indent=1, ensure_ascii=False))
        return 0

    d = prepare(nq, es, daily, "dev")
    rep, base = evaluate(d, N_GLOBAL)
    rep["buy_and_hold"] = buy_and_hold(daily, d.sessions)
    rep["veredicto"], rep["criterios"] = verdict(rep)
    dev_path.write_text(json.dumps(rep, indent=1, ensure_ascii=False), encoding="utf-8")
    base.to_csv(OUT / "dev_trades.csv", index=False)
    print(json.dumps({k: v for k, v in rep.items() if k != "sensibilidad"}, indent=1, ensure_ascii=False))
    s = entries(find_setups(d.nq, d.es), d.bias).set_index("session")
    q, e = align(d.nq, d.es)
    for i, (_, t) in enumerate(base.sample(min(10, len(base)), random_state=33).sort_values("session").iterrows()):
        draw(t, s.loc[t["session"]], q, e, OUT / f"op_{i + 1:02d}_{t['session']:%Y%m%d}.png")
    return 0


if __name__ == "__main__":
    sys.exit(main())
