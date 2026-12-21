"""[019] Replicación crítica de las estrategias del reel (RESEARCH_LOG [019]).

Ejecuta 019d (momentum absoluto 12 meses, Nasdaq 100) y 019a (IBS, S&P 500) con datos diarios.
019b (Turnaround Tuesday) y 019c (ruptura en USD/JPY) quedan para sesiones posteriores.

Salidas: reports/e019_replication.json, reports/e019_<id>_grid.csv, reports/figures/e019_*.png,
reports/replicacion_reel.md
"""
from __future__ import annotations

import json
from functools import partial

import numpy as np
import pandas as pd

from qr.data.store import ROOT
from qr.replication import data as rd
from qr.replication.report import COST_SCENARIOS, _slice_trades, grid, period_report, reproduces, verdict
from qr.replication.trades import trade_stats, trades_to_daily
from qr.strategies.abs_momentum import abs_momentum_trades
from qr.strategies.ibs import ibs_trades
from qr.strategies.range_breakout import range_breakout_trades, server_time
from qr.strategies.turnaround_tuesday import turnaround_tuesday_trades
from qr.validation.report import to_jsonable
from qr.validation.stats import dsr

N_TRIALS = 43
N_BOOT = 2000
REPORTS = ROOT / "reports"
FIG = REPORTS / "figures"
PERIODS = {"previo": (None, "2015-12-31"), "reproduccion": ("2016-01-01", "2023-12-31"),
           "completo": (None, "2023-12-31")}
ETF_BPS = 3.0
IBS_EXTRA_BPS = 2.0
INDEX_EU_BPS = 5.0
FUT_BPS = 2.0

ANNOUNCED = {
    "019a": {"name": "IBS < 0,20 (S&P 500)", "win_rate": 0.62, "profit_factor": 1.40, "years": "10/11"},
    "019b": {"name": "Turnaround Tuesday (Dow 30)", "win_rate": 0.58, "profit_factor": 1.52, "years": "9/11"},
    "019c": {"name": "Ruptura rango 6 h (USD/JPY)", "win_rate": 0.48, "profit_factor": 1.19, "years": "9/11"},
    "019d": {"name": "Momentum absoluto 12 m (Nasdaq 100)", "win_rate": 0.61, "profit_factor": 1.64, "years": "8/11"},
}


# ---------------------------------------------------------------- instrumentos
def ndx() -> tuple[pd.DataFrame, pd.Series]:
    """QQQ (retorno total) desde 1999-03, ^NDX (precio) antes. Señal: cierre de ^NDX."""
    idx_bars, etf = rd.load_bars("^NDX"), rd.load_bars("QQQ")
    b = rd.splice(idx_bars, etf)
    return b, idx_bars["close"].reindex(b.index).ffill()


def spx() -> pd.DataFrame:
    return rd.load_bars("SPY")


# ---------------------------------------------------------------- núcleo común
def _key(r: dict) -> dict:
    s, b, e = r["strategy"], r["buy_hold"], r["buy_hold_same_exposure"]
    return {"start": s["start"], "end": s["end"], "years": s["years"],
            "n_trades": s.get("n_trades", 0), "win_rate": s.get("win_rate"), "profit_factor": s.get("profit_factor"),
            "profitable_years": f"{s['profitable_years']}/{s['years_count']}" if "years_count" in s else None,
            "avg_trade": s.get("avg_trade"), "cagr": s["cagr"], "sharpe": s["sharpe"], "sortino": s["sortino"],
            "max_dd": s["max_dd"], "max_dd_days": s["max_dd_days"], "exposure": s["exposure"],
            "bh_cagr": b["cagr"], "bh_sharpe": b["sharpe"], "bh_sortino": b["sortino"], "bh_max_dd": b["max_dd"],
            "bh_max_dd_days": b["max_dd_days"], "bh_profitable_years": f"{b['profitable_years']}/{b['years']}",
            "bh_exp_cagr": e["cagr"], "bh_exp_max_dd": e["max_dd"], "dsr": r.get("dsr"),
            **{f"review_{k}": v for k, v in r.get("strategy_alt_trades", {}).items()
               if k in ("n_trades", "win_rate", "profit_factor", "top5_share_of_profit")}}


def _report(trades, bars, rf_d, bps, period, fin=0.0, n_trials=0, n_boot=0, stat_trades=None):
    a, b = PERIODS[period]
    r = period_report(trades, bars, rf_d, bps, a, b, fin, n_trials, n_boot)
    r["strategy"]["years_count"] = len(r["strategy"]["by_year"])
    if stat_trades is not None:   # estadísticas por operación con otra definición de operación
        r["strategy_alt_trades"] = trade_stats(_slice_trades(stat_trades, a, b), bps, fin)
    return r


def evaluate(key: str, make, bars: pd.DataFrame, rf_d: pd.Series, bps: float, grid_params: list[dict],
             other: dict[str, tuple[pd.DataFrame, float]], stat_make=None, extra: dict | None = None) -> dict:
    """make(**params) -> operaciones sobre `bars`. Todo lo pre-registrado para una estrategia."""
    tr = make()
    st = stat_make() if stat_make else None
    out: dict = {"announced": ANNOUNCED[key], "cost_bps_per_side": bps}
    rep = {p: _report(tr, bars, rf_d, bps, p, stat_trades=st) for p in ("previo", "reproduccion")}
    rep["completo"] = _report(tr, bars, rf_d, bps, "completo", n_trials=N_TRIALS, n_boot=N_BOOT, stat_trades=st)
    out["periods"] = {p: {"key": _key(r), "full": r} for p, r in rep.items()}
    got = rep["reproduccion"].get("strategy_alt_trades") or rep["reproduccion"]["strategy"]
    out["reproduces"] = bool(reproduces(ANNOUNCED[key], got)) if got.get("n_trades") else False
    out["reproduction_stats"] = {k: got.get(k) for k in ("n_trades", "win_rate", "profit_factor")}
    # costes
    out["costs"] = {}
    for name, (mult, fin) in COST_SCENARIOS.items():
        out["costs"][name] = {p: _key(_report(tr, bars, rf_d, bps * mult, p, fin)) for p in ("reproduccion", "completo")}
    # parrilla
    g = grid(make, grid_params, bars, rf_d, bps, {p: PERIODS[p] for p in ("previo", "reproduccion", "completo")})
    g.to_csv(REPORTS / f"e019_{key}_grid.csv", index=False)
    full_cells = g[g["period"] == "completo"]
    out["grid_share_beats_bh"] = float(full_cells["beats_bh"].mean())
    out["grid_cells"] = int(len(full_cells))
    ex = rep["completo"]["strategy"]
    daily = trades_to_daily(tr, bars["aclose"], bps, rf_d).loc[:PERIODS["completo"][1]]
    out["dsr_pessimistic"] = float(dsr(daily["ret"] - rf_d.reindex(daily.index).fillna(0), N_TRIALS + len(full_cells)))
    # otros mercados
    out["other_markets"] = {}
    for name, (ob, obps, *orf_) in other.items():
        otr = make(bars=ob)
        orf = orf_[0] if orf_ else rd.rf_daily(RF, ob.index)
        out["other_markets"][name] = {p: _key(period_report(otr, ob, orf, obps, *PERIODS[p]))
                                      for p in ("previo", "reproduccion", "completo")}
    if extra:
        out.update(extra)
    pf_x2 = out["costs"]["x2"]["completo"]["profit_factor"] or np.nan
    top5 = None
    if stat_make is not None:   # concentración con la definición de operación del reel
        top5 = rep["completo"]["strategy_alt_trades"].get("top5_share_of_profit", np.nan)
        out["top5_note"] = {"per_review": top5, "merged": ex.get("top5_share_of_profit", np.nan)}
    v, why = verdict(rep["completo"], rep["previo"], rep["reproduccion"], pf_x2, out["grid_share_beats_bh"], top5)
    out["verdict"], out["verdict_reason"] = v, why
    return out


RF: pd.Series = pd.Series(dtype=float)


# ---------------------------------------------------------------- estrategias
def run_momentum() -> dict:
    bars0, sig = ndx()
    rf_d = rd.rf_daily(RF, bars0.index)

    def make(lookback: int = 12, bars: pd.DataFrame = bars0, per_month: bool = False):
        # en el Nasdaq la señal es el índice de precios; en otros mercados, su propio cierre
        return abs_momentum_trades(bars, sig if bars is bars0 else None, lookback, per_month=per_month)

    bars = bars0
    other = {"S&P 500 (SPY)": (spx(), ETF_BPS), "Dow (DIA)": (rd.load_bars("DIA"), ETF_BPS),
             "DAX": (rd.load_bars("^GDAXI"), INDEX_EU_BPS), "Euro Stoxx 50": (rd.load_bars("^STOXX50E"), INDEX_EU_BPS)}
    out = evaluate("019d", make, bars, rf_d, ETF_BPS, [{"lookback": k} for k in range(6, 13)], other,
                   stat_make=partial(make, per_month=True))
    out["instrument"] = "QQQ desde 1999-03-10 (retorno total); ^NDX (solo precio) antes. Señal: cierre de ^NDX."
    return out


def run_ibs() -> dict:
    bars = spx()
    rf_d = rd.rf_daily(RF, bars.index)
    bps = ETF_BPS + IBS_EXTRA_BPS

    def make(entry: float = 0.20, exit: float = 0.50, bars: pd.DataFrame = bars, execution: str = "close"):
        return ibs_trades(bars, entry, exit, execution)

    other = {"Nasdaq 100 (QQQ)": (rd.load_bars("QQQ"), bps), "Dow (DIA)": (rd.load_bars("DIA"), bps),
             "DAX": (rd.load_bars("^GDAXI"), INDEX_EU_BPS + IBS_EXTRA_BPS),
             "Euro Stoxx 50": (rd.load_bars("^STOXX50E"), INDEX_EU_BPS + IBS_EXTRA_BPS)}
    params = [{"entry": e, "exit": x} for e in (0.10, 0.15, 0.20, 0.25, 0.30) for x in (0.4, 0.5, 0.6, 0.7)]
    nxt = make(execution="next_open")
    diag = {p: _key(period_report(nxt, bars, rf_d, ETF_BPS, *PERIODS[p])) for p in ("previo", "reproduccion", "completo")}
    out = evaluate("019a", make, bars, rf_d, bps, params, other, extra={"diag_next_open": diag})
    out["instrument"] = "SPY (retorno total) desde 1993-01-29; las 15:55 se aproximan con el cierre (+2 pb por lado)."
    return out


def run_turnaround() -> dict:
    """Futuros: retornos en exceso (el colateral rinde rf aparte), así que rf = 0 en todo el cálculo."""
    bars0 = rd.load_bars("YM=F")
    zero = pd.Series(0.0, index=bars0.index)

    def make(n: int = 25, bars: pd.DataFrame = bars0):
        return turnaround_tuesday_trades(bars, n)

    def z(b):
        return pd.Series(0.0, index=b.index)

    es, nq = rd.load_bars("ES=F"), rd.load_bars("NQ=F")
    other = {"S&P 500 (ES)": (es, FUT_BPS, z(es)), "Nasdaq 100 (NQ)": (nq, FUT_BPS, z(nq)),
             "Dow ETF (DIA, sesión de contado)": (rd.load_bars("DIA"), ETF_BPS),
             "Euro Stoxx 50 (índice de contado)": (rd.load_bars("^STOXX50E"), INDEX_EU_BPS)}
    out = evaluate("019b", make, bars0, zero, FUT_BPS, [{"n": k} for k in range(20, 31)], other)
    out["instrument"] = ("Futuro YM (continuo de Yahoo, sesión casi 24 h; el lunes empieza el domingo a las 18:00 ET). "
                         "Retornos en exceso: Sharpe sin restar rf. El DAX no se usa: los datos de Yahoo no sirven.")
    return out


FX_COMMISSION_BPS = 0.35
FX_SLIP_PIPS = 0.3
FX_SPREAD_PIPS = 0.5        # solo si no hay velas ask (enmienda de [019])
FX_BID_ONLY_START = "2010-01-01"
PIP = {"USDJPY": 0.01, "EURUSD": 0.0001, "GBPUSD": 0.0001}


def fx_hourly(pair: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    from qr.broker.intraday import INTRADAY_DIR, load_chunks
    pre = "DUKA_" if (INTRADAY_DIR / f"DUKA_{pair}_BID_1h").exists() else ""
    bid = load_chunks(f"{pre}{pair}_BID_1h")
    try:
        ask = load_chunks(f"{pre}{pair}_ASK_1h")
    except FileNotFoundError:   # enmienda de [019]: solo bid desde 2010 y ask = bid + spread fijo
        bid = bid[bid.index >= pd.Timestamp(FX_BID_ONLY_START, tz="UTC")]
        ask = bid + FX_SPREAD_PIPS * PIP[pair]
    flat = (bid["high"] == bid["low"]).reindex(bid.index, fill_value=False)      # horas sin ticks (Dukascopy)
    bid, ask = bid[~flat], ask.reindex(bid.index)[~flat]
    idx = bid.index.intersection(ask.index)
    bid, ask = bid.loc[idx], ask.loc[idx]
    keep = idx < pd.Timestamp("2024-01-01", tz="UTC")
    return bid[keep], ask[keep]


def fx_daily(bid: pd.DataFrame, ask: pd.DataFrame) -> pd.DataFrame:
    """Barras diarias por día de servidor (lunes-viernes) con el medio, para el motor y para B&H spot."""
    mid = (bid + ask) / 2
    day = server_time(mid.index).normalize()
    g = mid.groupby(day)
    d = pd.DataFrame({"open": g["open"].first(), "high": g["high"].max(), "low": g["low"].min(), "close": g["close"].last()})
    d = d[d.index.weekday < 5]
    for c in ("open", "high", "low", "close"):
        d["a" + c] = d[c]
    return d


def run_breakout() -> dict:
    """FX al contado sin carry: la estrategia es intradía y el B&H se mide solo por el precio (rf = 0 en ambos)."""
    data = {p: fx_hourly(p) for p in ("USDJPY", "EURUSD", "GBPUSD")}

    def daily_of(p):
        return fx_daily(*data[p])

    d0 = daily_of("USDJPY")
    zero = pd.Series(0.0, index=d0.index)

    def make(n_bars: int = 6, bars: pd.DataFrame = d0, pair: str = "USDJPY", shift_hours: int = 0):
        b, a = data[pair]
        tr = range_breakout_trades(b, a, n_bars=n_bars, slip=FX_SLIP_PIPS * PIP[pair], shift_hours=shift_hours)
        return tr[tr["entry_date"].isin(bars.index)].reset_index(drop=True)

    other = {}
    for p in ("EURUSD", "GBPUSD"):
        dp = daily_of(p)
        other[p] = (dp, FX_COMMISSION_BPS, pd.Series(0.0, index=dp.index))
    # make(bars=...) en otros mercados tiene que usar su par
    def make_any(n_bars: int = 6, bars: pd.DataFrame = d0):
        pair = "USDJPY" if bars is d0 else ("EURUSD" if bars is other["EURUSD"][0] else "GBPUSD")
        return make(n_bars, bars, pair)

    shifts = {}
    for h in (-1, 1):
        tr = make(shift_hours=h)
        shifts[f"{h:+d} h"] = {p: _key(period_report(tr, d0, zero, FX_COMMISSION_BPS, *PERIODS[p])) for p in ("previo", "reproduccion", "completo")}
    out = evaluate("019c", make_any, d0, zero, FX_COMMISSION_BPS, [{"n_bars": k} for k in range(4, 9)], other,
                   extra={"server_time_shift": shifts})
    out["instrument"] = (f"USD/JPY al contado, barras horarias bid/ask de IBKR (IDEALPRO). Spread real de las barras, "
                         f"{FX_SLIP_PIPS} pips de deslizamiento por orden stop y {FX_COMMISSION_BPS} pb de comisión por lado. "
                         "B&H = USD/JPY al contado sin carry.")
    return out


# ---------------------------------------------------------------- figuras e informe
def figures(results: dict) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    FIG.mkdir(parents=True, exist_ok=True)
    g = pd.read_csv(REPORTS / "e019_019a_grid.csv")
    fig, axs = plt.subplots(1, 3, figsize=(15, 4.6))
    for ax, p in zip(axs, ("previo", "reproduccion", "completo")):
        h = g[g["period"] == p].assign(d=lambda x: x["sharpe"] - x["bh_sharpe"]).pivot(index="entry", columns="exit", values="d")
        im = ax.imshow(h.values, cmap="RdBu", vmin=-0.6, vmax=0.6, origin="lower")
        ax.set_xticks(range(h.shape[1]), [f"{c:.1f}" for c in h.columns]); ax.set_yticks(range(h.shape[0]), [f"{r:.2f}" for r in h.index])
        for i in range(h.shape[0]):
            for j in range(h.shape[1]):
                ax.text(j, i, f"{h.values[i, j]:+.2f}", ha="center", va="center", fontsize=8)
        ax.set_title(f"IBS SPY, {p}\nSharpe − Sharpe B&H", fontsize=10); ax.set_xlabel("salida IBS >"); ax.set_ylabel("entrada IBS <")
    fig.colorbar(im, ax=axs, shrink=0.8); fig.savefig(FIG / "e019_019a_heatmap.png", dpi=110, bbox_inches="tight"); plt.close(fig)

    g = pd.read_csv(REPORTS / "e019_019d_grid.csv")
    fig, ax = plt.subplots(figsize=(7, 4))
    for p in ("previo", "reproduccion", "completo"):
        h = g[g["period"] == p]
        ax.plot(h["lookback"], h["sharpe"] - h["bh_sharpe"], marker="o", label=p)
    ax.axhline(0, color="k", lw=0.8); ax.set_xlabel("lookback (meses)"); ax.set_ylabel("Sharpe − Sharpe B&H")
    ax.set_title("Momentum absoluto Nasdaq 100: sensibilidad"); ax.legend()
    fig.savefig(FIG / "e019_019d_sensitivity.png", dpi=110, bbox_inches="tight"); plt.close(fig)

    if "019b" in results:
        bars = rd.load_bars("YM=F")
        d = trades_to_daily(turnaround_tuesday_trades(bars), bars["aclose"], FUT_BPS)
        fig, ax = plt.subplots(figsize=(9, 4))
        ax.plot((1 + d["ret"]).cumprod(), label="Turnaround Tuesday (YM, neto)")
        ax.plot((1 + bars["aclose"].pct_change().loc[d.index].fillna(0)).cumprod(), label="YM comprado y mantenido", alpha=0.7)
        ax.set_yscale("log"); ax.axvline(pd.Timestamp("2016-01-01"), color="k", lw=0.8, ls="--"); ax.legend()
        ax.set_title("Turnaround Tuesday: curva de capital (escala log)")
        fig.savefig(FIG / "e019_019b_equity.png", dpi=110, bbox_inches="tight"); plt.close(fig)


def _pct(x):
    return "n/d" if x is None or (isinstance(x, float) and not np.isfinite(x)) else f"{100 * x:.0f}%"


def _f(x, d=2):
    return "n/d" if x is None or (isinstance(x, float) and not np.isfinite(x)) else f"{x:.{d}f}"


def markdown(results: dict) -> str:
    L = ["# Replicación del reel (italian_founder) — anunciado vs reproducido vs fuera de muestra", "",
         "Generado por `scripts/e019_replication.py` (RESEARCH_LOG [019]). Reproducción: 2016-2023 (2024+ es holdout sellado). "
         "Fuera de muestra: desde el inicio de los datos hasta 2015. Costes ×1. Sharpe en exceso sobre T-bill.", "",
         "| id | Estrategia | Anunciado WR / PF / años | Reproducido 2016-23 WR / PF / años | Previo WR / PF | Sharpe estr. (B&H) previo | Sharpe estr. (B&H) 2016-23 | Exposición | DSR N=43 | Veredicto |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    for key in ("019a", "019b", "019c", "019d"):
        a = ANNOUNCED[key]
        r = results.get(key)
        if r is None:
            L.append(f"| {key} | {a['name']} | {_pct(a['win_rate'])} / {a['profit_factor']:.2f} / {a['years']} | pendiente | | | | | | |")
            continue
        rp, pv, cp = (r["periods"][p]["key"] for p in ("reproduccion", "previo", "completo"))
        rs = r["reproduction_stats"]
        L.append(f"| {key} | {a['name']} | {_pct(a['win_rate'])} / {a['profit_factor']:.2f} / {a['years']} | "
                 f"{_pct(rs['win_rate'])} / {_f(rs['profit_factor'])} / {rp['profitable_years']} | "
                 f"{_pct(pv.get('review_win_rate', pv['win_rate']))} / {_f(pv.get('review_profit_factor', pv['profit_factor']))} | {_f(pv['sharpe'])} ({_f(pv['bh_sharpe'])}) | "
                 f"{_f(rp['sharpe'])} ({_f(rp['bh_sharpe'])}) | {_pct(cp['exposure'])} | {_f(cp['dsr'])} | **{r['verdict']}**: {r['verdict_reason']} |")
    L += ["", "## Métricas completas (costes ×1)", ""]
    for key, r in results.items():
        L += [f"### {key} {ANNOUNCED[key]['name']}", "", r.get("instrument", ""), "",
              "| Periodo | Ops | WR | PF | Ret/op | CAGR | Sharpe | Sortino | MaxDD | Días DD | Expo | B&H CAGR | B&H Sharpe | B&H MaxDD | B&H a igual expo CAGR / MaxDD |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for p in ("previo", "reproduccion", "completo"):
            k = r["periods"][p]["key"]
            L.append(f"| {p} {k['start'][:4]}-{k['end'][:4]} | {k['n_trades']} | {_pct(k['win_rate'])} | {_f(k['profit_factor'])} | "
                     f"{_f(100 * k['avg_trade'] if k['avg_trade'] is not None else None)}% | {_pct(k['cagr'])} | {_f(k['sharpe'])} | {_f(k['sortino'])} | "
                     f"{_pct(k['max_dd'])} | {k['max_dd_days']} | {_pct(k['exposure'])} | {_pct(k['bh_cagr'])} | {_f(k['bh_sharpe'])} | "
                     f"{_pct(k['bh_max_dd'])} | {_pct(k['bh_exp_cagr'])} / {_pct(k['bh_exp_max_dd'])} |")
        if "top5_note" in r:
            L.append("")
            L.append("Win rate y PF por revisión mensual (cada mes invertido = una operación, como cuenta el reel): " + "; ".join(
                f"{p} {_pct(r['periods'][p]['key'].get('review_win_rate'))} / {_f(r['periods'][p]['key'].get('review_profit_factor'))}"
                f" ({r['periods'][p]['key'].get('review_n_trades')} meses)" for p in ("previo", "reproduccion", "completo"))
                + ". La tabla de arriba cuenta cada tramo continuo invertido como una operación.")
        c = r["periods"]["completo"]["full"]
        d = c.get("delta_sharpe_vs_bh", {})
        L += ["", f"- ΔSharpe vs B&H (completo): {_f(d.get('diff'))} [IC95% {_f(d.get('ci_low'))}, {_f(d.get('ci_high'))}]. "
              f"DSR N=43: {_f(c['dsr'])}; DSR pesimista N={N_TRIALS + r['grid_cells']}: {_f(r['dsr_pessimistic'])}.",
              f"- Concentración (completo): 5 mejores operaciones = {_pct(r.get('top5_note', {}).get('per_review', c['strategy'].get('top5_share_of_profit')))} del beneficio; "
              f"mejor año ({c['strategy']['best_year']}) = {_pct(c['strategy']['best_year_share_of_log_return'])} del log-retorno.",
              f"- Parrilla: {_pct(r['grid_share_beats_bh'])} de {r['grid_cells']} celdas con Sharpe > B&H (periodo completo).",
              "- Costes (completo): " + "; ".join(f"{n}: Sharpe {_f(v['completo']['sharpe'])}, PF {_f(v['completo']['profit_factor'])}"
                                                  for n, v in r["costs"].items()) + ".",
              "- Otros mercados (Sharpe estr. / B&H, completo): " + "; ".join(
                  f"{n} {v['completo']['start'][:4]}+: {_f(v['completo']['sharpe'])} / {_f(v['completo']['bh_sharpe'])}"
                  for n, v in r["other_markets"].items()) + "."]
        if "server_time_shift" in r:
            L.append("- Sensibilidad a la hora del servidor (Sharpe completo / PF): " + "; ".join(
                f"{h}: {_f(v['completo']['sharpe'])} / {_f(v['completo']['profit_factor'])}" for h, v in r["server_time_shift"].items()) + ".")
        if "diag_next_open" in r:
            dn = r["diag_next_open"]
            L.append(f"- Diagnóstico sin look-ahead (ejecución en la apertura siguiente): Sharpe previo {_f(dn['previo']['sharpe'])}, "
                     f"2016-23 {_f(dn['reproduccion']['sharpe'])}, PF completo {_f(dn['completo']['profit_factor'])}.")
        L.append("")
    return "\n".join(L)


def run() -> int:
    global RF
    RF = rd.load_rf()
    results = {"019d": run_momentum(), "019a": run_ibs(), "019b": run_turnaround()}
    try:
        results["019c"] = run_breakout()
    except FileNotFoundError as e:
        print("019c sin datos horarios todavía:", e)
    REPORTS.mkdir(exist_ok=True)
    slim = {k: {kk: vv for kk, vv in v.items() if kk != "periods"} | {"periods": {p: x["key"] for p, x in v["periods"].items()},
                                                                     "by_year": v["periods"]["completo"]["full"]["strategy"]["by_year"]}
            for k, v in results.items()}
    (REPORTS / "e019_replication.json").write_text(json.dumps(to_jsonable(slim), indent=2, ensure_ascii=False), encoding="utf-8")
    figures(results)
    (REPORTS / "replicacion_reel.md").write_text(markdown(results), encoding="utf-8")
    for k, v in results.items():
        print(k, v["verdict"], "-", v["verdict_reason"])
    return 0
