"""[032] Compras oportunistas de insiders: estudio de eventos y cartera en tiempo calendario.

Requiere scripts/download_form4.py y scripts/download_e032_prices.py.
Uso: python scripts/e032_insider_purchases.py [--dir data/raw/form4]
Salida: reports/e032_insider_purchases.json, reports/e032_events.csv.gz (sin datos con licencia), figura.
"""
import argparse
import glob
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from qr.positioning import form4
from qr.studies import e032_insider_purchases as e
from qr.validation.bootstrap import bootstrap_sharpe_diff, bootstrap_sharpe
from qr.validation.stats import dsr

N_TRIALS = 64
START, END = "2012-01-01", "2023-12-31"
CAP_MIN = 300e6


def ann_sharpe(r):
    r = r.dropna()
    return float(np.sqrt(252) * r.mean() / r.std(ddof=1))


def mdd(r):
    c = (1 + r).cumprod()
    return float((c / c.cummax() - 1).min())


def summarize(port, iwm, spy, label):
    d = pd.DataFrame({"p": port["ret"], "iwm": iwm, "spy": spy}).dropna()
    inv = port["n"].reindex(d.index) > 0
    hedged = (d["p"] - d["iwm"]).where(inv, 0.0)
    mu, t = e.newey_west_t(hedged, 20)
    out = {
        "label": label,
        "days": int(len(d)), "days_invested": float(inv.mean()), "mean_positions": float(port["n"].reindex(d.index).mean()),
        "hedged_mean_daily": mu, "hedged_ann": mu * 252, "hedged_t_nw20": t,
        "hedged_sharpe": ann_sharpe(hedged), "hedged_dsr": float(dsr(hedged, N_TRIALS)),
        "hedged_boot": bootstrap_sharpe(hedged, 2000, 20),
        "long_sharpe": ann_sharpe(d["p"]), "iwm_sharpe": ann_sharpe(d["iwm"]), "spy_sharpe": ann_sharpe(d["spy"]),
        "long_cagr": float((1 + d["p"]).prod() ** (252 / len(d)) - 1),
        "iwm_cagr": float((1 + d["iwm"]).prod() ** (252 / len(d)) - 1),
        "spy_cagr": float((1 + d["spy"]).prod() ** (252 / len(d)) - 1),
        "long_mdd": mdd(d["p"]), "iwm_mdd": mdd(d["iwm"]), "spy_mdd": mdd(d["spy"]),
        "long_skew": float(d["p"].skew()), "beta_iwm": float(np.cov(d["p"], d["iwm"])[0, 1] / d["iwm"].var()),
        "worst_month_long": float(((1 + d["p"]).resample("ME").prod() - 1).min()),
        "dsharpe_vs_iwm": bootstrap_sharpe_diff(d["p"], d["iwm"], 2000, 20),
        "dsharpe_vs_spy": bootstrap_sharpe_diff(d["p"], d["spy"], 2000, 20),
    }
    out["pasa"] = bool(out["hedged_t_nw20"] > 3 and out["hedged_dsr"] >= 0.95 and out["dsharpe_vs_iwm"]["ci_low"] > 0)
    return out, hedged, d


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", type=Path, default=Path("data/raw/form4"))
    a = ap.parse_args()
    ev = pd.read_parquet(a.dir / "events_all.parquet")
    ev = ev[(ev["filing_date"] >= START) & (ev["filing_date"] <= END)].reset_index(drop=True)
    sh = pd.read_parquet(a.dir / "shares_frames.parquet")
    ev["shares_out"] = form4.shares_asof(ev, sh)
    ev["cap_form4"] = ev["shares_out"] * ev["price"]  # capitalización aproximada con el precio del Form 4

    allf = a.dir / "e032_prices_all.parquet"
    files = [allf] if allf.exists() else sorted(glob.glob(str(a.dir / "prices" / "*.parquet")))
    px_all = pd.concat([pd.read_parquet(f) for f in files]).drop_duplicates(["date", "ticker"])
    bad = px_all.loc[px_all["Adj Close"] <= 0, "ticker"].unique()  # ajustes de Yahoo rotos
    px_all = px_all[~px_all["ticker"].isin(bad)]
    px_all["date"] = pd.to_datetime(px_all["date"])
    px_all = px_all[px_all["date"] <= END]
    groups = {t: g.set_index("date").sort_index() for t, g in px_all.groupby("ticker")}
    cal = groups["SPY"].index
    iwm = groups["IWM"]["Adj Close"].pct_change()
    spy = groups["SPY"]["Adj Close"].pct_change()
    pxs = {}

    def getpx(t):
        if t not in pxs:
            g = groups.get(t)
            if g is None or len(g) < 30:
                pxs[t] = None
            else:
                spl = g["Stock Splits"] if "Stock Splits" in g else None
                pxs[t] = e.make_px(g, spl[spl > 0] if spl is not None else None)
        return pxs[t]

    rows, paths = [], {}
    for i, r in ev.iterrows():
        p = getpx(r["ticker"])
        rec = {"has_px": p is not None}
        if p is not None:
            # filtro de precio: cierre real del día de la operación (o el anterior) vs precio declarado
            j = p.raw_close.index.searchsorted(r["trans_date"], side="right") - 1
            ref = p.raw_close.iloc[j] if j >= 0 else np.nan
            rec["px_ratio"] = float(ref / r["price"]) if np.isfinite(ref) else np.nan
            res = e.event_path(p, r["filing_date"])
            res2 = e.event_path(p, r["filing_date"], cost_mult=2.0)
            if res is not None:
                days, g, n, info = res
                rec.update(info)
                rec["cap"] = r["shares_out"] * info["prev_raw_close"]
                ib = iwm.reindex(days).fillna(0).to_numpy()
                rec["car21_gross"] = float(np.prod(1 + g) - np.prod(1 + ib))
                rec["car21_net"] = float(np.prod(1 + n) - np.prod(1 + ib))
                rec["car5_gross"] = float(np.prod(1 + g[:5]) - np.prod(1 + ib[:5]))
                res63 = e.event_path(p, r["filing_date"], hold=63)
                if res63 is not None:
                    d63, g63, n63, _ = res63
                    ib63 = iwm.reindex(d63).fillna(0).to_numpy()
                    rec["car63_gross"] = float(np.prod(1 + g63) - np.prod(1 + ib63))
                    rec["car63_net"] = float(np.prod(1 + n63) - np.prod(1 + ib63))
                paths[i] = (days, g, n, res2[2])
        rows.append(rec)
    ev = pd.concat([ev, pd.DataFrame(rows)], axis=1)
    ev["ok"] = ev["has_px"] & ev["px_ratio"].between(0.75, 1.25) & ev["cap"].gt(CAP_MIN) & ev.index.isin(list(paths))

    # cobertura (sesgo de supervivencia): eventos con cap aprox. (Form 4) > 300 M$
    big = ev["cap_form4"] > CAP_MIN
    cover = {
        "tickers_excluded_bad_adj": [str(t) for t in bad],
        "events_2012_2023": int(len(ev)),
        "with_shares": int(ev["shares_out"].notna().sum()),
        "cap_form4_gt_300m": int(big.sum()),
        "of_which_with_yahoo_px": float(ev.loc[big, "has_px"].mean()),
        "of_which_px_match": float(ev.loc[big & ev["has_px"], "px_ratio"].between(0.75, 1.25).mean()),
        "final_ok": int(ev["ok"].sum()),
    }

    results, hedged_series = {}, {}
    idx = cal[(cal >= START) & (cal <= END)]
    for key, mask in {"032a_oportunistas": ev["opportunistic"], "032b_no_rutinarias": ev["nonroutine"]}.items():
        sel = ev[ev["ok"] & mask]
        res = {}
        for costs, k in [("net", 2), ("gross", 1), ("net_x2", 3)]:
            port = e.calendar_portfolio([(paths[i][0], paths[i][k]) for i in sel.index], idx)
            s, h, d = summarize(port, iwm, spy, f"{key}_{costs}")
            res[costs] = s
            if costs == "net":
                hedged_series[key] = h
                sub = {}
                for lo, hi in [("2012-01-01", "2017-12-31"), ("2018-01-01", "2023-12-31")]:
                    hh = h[lo:hi]
                    m, t = e.newey_west_t(hh, 20)
                    sub[f"{lo[:4]}-{hi[:4]}"] = {"hedged_ann": m * 252, "t_nw20": t}
                res["subperiods"] = sub
        terc = {}
        q = sel["cap"].quantile([1 / 3, 2 / 3]).to_numpy()
        for name, mm in [("T1_pequeñas", sel["cap"] <= q[0]), ("T2", (sel["cap"] > q[0]) & (sel["cap"] <= q[1])),
                         ("T3_grandes", sel["cap"] > q[1])]:
            ss = sel[mm]
            port = e.calendar_portfolio([(paths[i][0], paths[i][2]) for i in ss.index], idx)
            hh = (port["ret"] - iwm.reindex(idx).fillna(0)).where(port["n"] > 0, 0.0)
            m, t = e.newey_west_t(hh, 20)
            terc[name] = {"cap_range_musd": [float(ss["cap"].min() / 1e6), float(ss["cap"].max() / 1e6)],
                          "n": int(len(ss)), "car21_net_mean": float(ss["car21_net"].mean()),
                          "hedged_ann": m * 252, "t_nw20": t}
        res["terciles"] = terc
        res["events"] = int(len(sel))
        res["events_per_year"] = sel.groupby(sel["filing_date"].dt.year).size().to_dict()
        res["car"] = {c: {"mean": float(sel[c].mean()), "median": float(sel[c].median()), "n": int(sel[c].notna().sum())}
                      for c in ["car5_gross", "car21_gross", "car21_net", "car63_gross", "car63_net"]}
        res["half_spread_median_bp"] = float(sel["half_spread"].median() * 1e4)
        # cota de supervivencia: CAR21 neto medio que deberían tener los eventos perdidos para anular el medio
        lost = int((big & mask & ~ev["has_px"]).sum())
        kept = len(sel)
        mean_k = sel["car21_net"].mean()
        res["survivorship_bound"] = {"lost_events_no_px": lost, "kept": kept,
                                     "car21_net_lost_needed_to_zero": float(-mean_k * kept / lost) if lost else None}
        results[key] = res

    out = {"id": "032", "n_trials": N_TRIALS, "period": [START, END], "coverage": cover, "results": results}
    Path("reports").mkdir(exist_ok=True)
    Path("reports/e032_insider_purchases.json").write_text(json.dumps(out, indent=1, default=str, ensure_ascii=False), encoding="utf-8")
    cols = ["filing_date", "trans_date", "ticker", "issuer_cik", "value", "n_insiders", "opportunistic", "nonroutine",
            "cap", "half_spread", "car5_gross", "car21_gross", "car21_net", "car63_gross", "car63_net", "ok"]
    ev[cols].to_csv("reports/e032_events.csv.gz", index=False)

    fig, ax = plt.subplots(figsize=(9, 4.5))
    for k, h in hedged_series.items():
        ax.plot((1 + h).cumprod(), label=f"{k} − IWM (neto)")
    ax.axhline(1, color="k", lw=0.5)
    ax.set_title("[032] Compras de insiders: cartera en tiempo calendario cubierta con IWM")
    ax.legend()
    Path("reports/figures").mkdir(parents=True, exist_ok=True)
    fig.savefig("reports/figures/e032_hedged.png", dpi=120, bbox_inches="tight")
    print(json.dumps({"coverage": cover, **{k: {c: (v[c]["hedged_ann"], v[c]["hedged_t_nw20"], v[c]["hedged_dsr"],
           v[c]["dsharpe_vs_iwm"]["diff"], v[c]["dsharpe_vs_iwm"]["ci_low"], v[c]["pasa"]) for c in ["net", "gross", "net_x2"]}
           for k, v in results.items()}}, indent=1, default=str))
