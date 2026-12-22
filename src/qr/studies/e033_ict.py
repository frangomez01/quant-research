"""[033] Backtest y evaluación de ICT bias + SMT + IFVG. Diseño fijado en RESEARCH_LOG [033]."""
from __future__ import annotations

from dataclasses import dataclass, replace
from itertools import pairwise

import numpy as np
import pandas as pd

from qr.backtest.metrics import drawdown, sharpe
from qr.strategies.ict_smt_ifvg import (
    BASE,
    NY,
    Params,
    align,
    daily_bias,
    entries,
    find_setups,
    session_of,
)
from qr.studies.e033_ict_data import HOLDOUT, rth_counts
from qr.validation.stats import dsr

OPEN, LAST_ENTRY, FORCED = 570, 690, 955   # 9:30, 11:30 y 15:55 ET en minutos


@dataclass(frozen=True)
class Costs:
    fee: float = 0.624        # $ por contrato y lado
    slip_ticks: float = 1.0
    tick: float = 0.25
    point_value: float = 2.0
    capital: float = 100_000.0
    risk: float = 500.0

    def times(self, k: float) -> Costs:
        return replace(self, fee=self.fee * k, slip_ticks=self.slip_ticks * k)


class Bars:
    """Velas de NQ de cada sesión entre las 9:30 y las 15:54 ET, como matrices."""

    def __init__(self, nq: pd.DataFrame):
        ny = nq.index.tz_convert(NY)
        m = np.asarray(ny.hour * 60 + ny.minute)
        keep = (m >= OPEN) & (m < FORCED)
        d, m = nq[keep], m[keep]
        ses = session_of(d.index)
        x = d[["open", "high", "low", "close"]].to_numpy(float)
        cuts = np.flatnonzero(np.r_[True, ses[1:] != ses[:-1], True])
        self.day = {ses[a]: (m[a:b], x[a:b]) for a, b in pairwise(cuts)}


def exit_trade(minutes: np.ndarray, x: np.ndarray, start: int, side: int, stop: float, target: float,
               tick: float = 0.25, optimistic: bool = False) -> tuple[float, str, int]:
    """Salida desde la vela de entrada (posición `start`): (precio sin slippage, motivo, posición).

    Stop antes que objetivo en la misma vela; objetivo solo si se supera en 1 tick y nunca en la vela
    de entrada; si abre más allá del stop, a la apertura. `optimistic` resuelve al revés las dos
    ambigüedades (gana el objetivo): no es una variante, solo acota lo que oculta la vela de 1 minuto.
    """
    o, h, lo, c = x[start:].T
    if side < 0:
        o, h, lo, c, stop, target = -o, -lo, -h, -c, -stop, -target
    is_stop = lo <= stop + 1e-9
    is_target = h >= target + tick - 1e-9
    is_target[0] &= optimistic
    ks = int(np.argmax(is_stop)) if is_stop.any() else len(o)
    kt = int(np.argmax(is_target)) if is_target.any() else len(o)
    if ks == kt == len(o):
        px, why, k = c[-1], "cierre", len(o) - 1
    elif ks < kt or (ks == kt and not optimistic):
        px, why, k = (o[ks] if ks > 0 and o[ks] < stop else stop), "stop", ks
    else:
        px, why, k = target, "objetivo", kt
    return side * float(px), why, start + k


def net_result(side: int, entry: float, stop: float, exit_px: float, why: str, c: Costs,
               market_entry: bool = False) -> dict:
    dist = side * (entry - stop)
    n = int(c.risk // (dist * c.point_value))
    slips = (why != "objetivo") + market_entry
    gross_pts = side * (exit_px - entry)
    cost_pts = slips * c.slip_ticks * c.tick + 2 * c.fee / c.point_value
    return {"contracts": n, "R_gross": gross_pts / dist, "R_net": (gross_pts - cost_pts) / dist,
            "pnl": n * c.point_value * (gross_pts - cost_pts)}


def market_entries(setups: pd.DataFrame, nq: pd.DataFrame, bias: pd.Series | None) -> pd.DataFrame:
    """Ablación C: a la apertura de la vela siguiente a conocerse la SMT. `nq` ya alineado con ES."""
    pos = nq.index.get_indexer(pd.DatetimeIndex(setups["t_known"])) + 1
    s = setups[pos < len(nq)].copy()
    pos = pos[pos < len(nq)]
    t = nq.index[pos]
    s["t_fill"], s["entry"] = t, nq["open"].to_numpy()[pos]
    ny = t.tz_convert(NY)
    m = np.asarray(ny.hour * 60 + ny.minute)
    ok = ((session_of(t) == pd.DatetimeIndex(s["session"])) & (m >= OPEN) & (m < LAST_ENTRY)
          & (s["side"] * (s["entry"] - s["stop"]) > 0).to_numpy())
    return entries(s[ok], bias)


def run_trades(e: pd.DataFrame, bars: Bars, rr: float, c: Costs, market_entry: bool = False,
               optimistic: bool = False) -> pd.DataFrame:
    rows = []
    for t in e.itertuples(index=False):
        minutes, x = bars.day[t.session]
        ny = t.t_fill.tz_convert(NY)
        k = int(np.searchsorted(minutes, ny.hour * 60 + ny.minute))
        target = t.entry + rr * (t.entry - t.stop)
        px, why, j = exit_trade(minutes, x, k, t.side, t.stop, target, c.tick, optimistic)
        rows.append({"session": t.session, "side": t.side, "t_fill": t.t_fill, "entry_minute": int(minutes[k]),
                     "entry": t.entry, "stop": t.stop, "target": target, "exit": px, "reason": why,
                     "exit_minute": int(minutes[j]), **net_result(t.side, t.entry, t.stop, px, why, c, market_entry)})
    cols = ["session", "side", "t_fill", "entry_minute", "entry", "stop", "target", "exit", "reason", "exit_minute",
            "contracts", "R_gross", "R_net", "pnl"]
    return pd.DataFrame(rows, columns=cols)


def bootstrap_mean(x: np.ndarray, n: int = 10_000, seed: int = 33) -> tuple[float, float]:
    if len(x) < 2:
        return np.nan, np.nan
    rng = np.random.default_rng(seed)
    m = np.concatenate([x[rng.integers(0, len(x), (1000, len(x)))].mean(axis=1) for _ in range(n // 1000)])
    return tuple(float(v) for v in np.percentile(m, [2.5, 97.5]))


def daily_returns(tr: pd.DataFrame, sessions: pd.DatetimeIndex, c: Costs) -> pd.Series:
    return tr.groupby("session")["pnl"].sum().reindex(sessions, fill_value=0.0) / c.capital


def additive_drawdown(r: pd.Series) -> float:
    """Caída máxima sobre el máximo previo, sin reinvertir (tamaño fijo en $)."""
    eq = np.r_[1.0, 1 + r.cumsum().to_numpy()]
    return float((eq / np.maximum.accumulate(eq) - 1).min())


def summarize(tr: pd.DataFrame, sessions: pd.DatetimeIndex, c: Costs) -> dict:
    """`tr` puede traer operaciones de 0 contratos: se cuentan y se excluyen."""
    zero = int((tr["contracts"] == 0).sum())
    tr = tr[tr["contracts"] > 0]
    r = daily_returns(tr, sessions, c)
    out = {"n": len(tr), "sin_contratos": zero}
    if tr.empty:
        return out
    g, net = tr["R_gross"].to_numpy(), tr["R_net"].to_numpy()
    by_year = tr.groupby(tr["session"].dt.year)["R_net"].agg(["size", "sum"])
    total = float(net.sum())
    return out | {
        "acierto": float((net > 0).mean()), "R_bruta": float(g.mean()), "R_bruta_ic95": bootstrap_mean(g),
        "R_neta": float(net.mean()), "R_neta_ic95": bootstrap_mean(net), "coste_medio_R": float((g - net).mean()),
        "stop_mediano_puntos": float((tr["entry"] - tr["stop"]).abs().median()),
        "motivos": tr["reason"].value_counts().to_dict(), "largos": int((tr["side"] == 1).sum()),
        "sharpe": sharpe(r) if r.std() > 0 else 0.0, "max_dd": additive_drawdown(r), "pnl_total": float(tr["pnl"].sum()),
        "R_total": total, "mejor_ano_pct": float(by_year["sum"].max() / total) if total > 0 else None,
        "por_ano": {int(y): {"n": int(v["size"]), "R": float(v["sum"])} for y, v in by_year.iterrows()}}


def random_control(tr: pd.DataFrame, bars: Bars, bias: pd.Series | None, rr: float, c: Costs, n: int = 1000,
                   seed: int = 33) -> np.ndarray:
    """Media de R neto de `n` réplicas con entradas al azar (mismo año, sentido, stop y contratos)."""
    rng = np.random.default_rng(seed)
    tr = tr[tr["contracts"] > 0]
    # sesiones con alguna vela en la franja: en las demás la estrategia tampoco puede entrar
    days = pd.DatetimeIndex(sorted(k for k, (m, _) in bars.day.items() if m[0] < LAST_ENTRY))
    groups = []
    for (y, side), g in tr.groupby([tr["session"].dt.year, "side"]):
        ok = days[(days.year == y) & (True if bias is None else bias.reindex(days).fillna(0).to_numpy() == side)]
        groups.append((ok, int(side), (g["entry"] - g["stop"]).abs().to_numpy()))
    out = np.empty(n)
    for b in range(n):
        r = []
        for ok, side, dist in groups:
            for i, d in zip(rng.choice(len(ok), len(dist), replace=False), dist, strict=True):
                minutes, x = bars.day[ok[i]]
                last = int(np.searchsorted(minutes, LAST_ENTRY))
                k = int(rng.integers(0, last))
                e = x[k, 0]
                stop = e - side * d
                px, why, _ = exit_trade(minutes, x, k, side, stop, e + rr * side * d, c.tick)
                r.append(net_result(side, e, stop, px, why, c)["R_net"])
        out[b] = np.mean(r)
    return out


@dataclass
class Data:
    nq: pd.DataFrame          # todas las velas de NQ
    es: pd.DataFrame
    sessions: pd.DatetimeIndex
    bias: pd.Series
    bars: Bars


def prepare(nq: pd.DataFrame, es: pd.DataFrame, daily_close: pd.Series, part: str) -> Data:
    """part = 'dev' (primer 80% de sesiones) o 'holdout' (el resto)."""
    ses = rth_counts(align(nq, es)[0]).index
    cut = int(np.floor(len(ses) * (1 - HOLDOUT)))
    ses = {"dev": ses[:cut], "holdout": ses[cut:]}[part]
    sel = [d[(session_of(d.index) >= ses[0]) & (session_of(d.index) <= ses[-1])] for d in (nq, es)]
    return Data(*sel, ses, daily_bias(daily_close, ses), Bars(sel[0]))


def variant(d: Data, p: Params = BASE, rr: float = 2.0, c: Costs | None = None, use_bias: bool = True,
            use_ifvg: bool = True, setups: pd.DataFrame | None = None,
            optimistic: bool = False) -> pd.DataFrame:
    c = c or Costs()
    s = find_setups(d.nq, d.es, p) if setups is None else setups
    s = s[s["session"].isin(d.sessions)]
    bias = d.bias if use_bias else None
    e = entries(s, bias) if use_ifvg else market_entries(s, align(d.nq, d.es)[0], bias)
    return run_trades(e, d.bars, rr, c, market_entry=not use_ifvg, optimistic=optimistic)


def evaluate(d: Data, n_global: int, n_random: int = 1000, log=print) -> tuple[dict, pd.DataFrame]:
    """Las 30 variantes, costes x2, control aleatorio y DSR. Devuelve informe y operaciones de la base."""
    c = Costs()
    setups = {(k, f): find_setups(d.nq, d.es, replace(BASE, pivot=k, fvg_atr=f)) for k in (3, 5, 8)
              for f in (0.0, 0.25, 0.5)}
    base_s = setups[5, 0.25]
    trades = {f"pivote {k} · FVG {f} · {rr}R": variant(d, rr=rr, setups=s)
              for (k, f), s in setups.items() for rr in (1.5, 2.0, 3.0)}
    base_key = "pivote 5 · FVG 0.25 · 2.0R"
    base = trades[base_key]
    abl = {"A completa": base, "B sin SMT": variant(d, replace(BASE, smt=False)),
           "C sin IFVG": variant(d, setups=base_s, use_ifvg=False), "D sin bias": variant(d, setups=base_s, use_bias=False)}
    log("variantes calculadas")
    rep = {"sesiones": len(d.sessions), "desde": str(d.sessions[0].date()), "hasta": str(d.sessions[-1].date()),
           "base": summarize(base, d.sessions, c),
           "base_costes_x2": summarize(variant(d, setups=base_s, c=c.times(2)), d.sessions, c),
           "cota_optimista": summarize(variant(d, setups=base_s, optimistic=True), d.sessions, c),
           "ablacion": {k: summarize(t, d.sessions, c) for k, t in abl.items()},
           "sensibilidad": {k: summarize(t, d.sessions, c) for k, t in trades.items()}}
    allv = {**{k: v for k, v in abl.items() if k != "A completa"}, **trades}
    sr = [daily_returns(t[t["contracts"] > 0], d.sessions, c) for t in allv.values()]
    sr_d = np.array([r.mean() / r.std() if r.std() > 0 else 0.0 for r in sr])
    rb = daily_returns(base[base["contracts"] > 0], d.sessions, c)
    if rb.std() > 0:
        rep["dsr"] = {str(n): float(dsr(rb, n, float(sr_d.var(ddof=1)))) for n in (len(allv), n_global)}
    if len(base):
        null = random_control(base, d.bars, d.bias, 2.0, c, n_random)
        rep["control"] = {"media": float(null.mean()), "p5": float(np.percentile(null, 5)),
                          "p95": float(np.percentile(null, 95)),
                          "percentil_estrategia": float(100 * (null < rep["base"]["R_neta"]).mean()), "n": n_random}
    return rep, base


def verdict(dev: dict, holdout: dict | None = None) -> tuple[str, dict]:
    """Criterio de fran. True = motivo de descarte."""
    b = dev["base"]
    lo, hi = b["R_neta_ic95"]
    checks = {"ic95_incluye_0": bool(lo <= 0), "no_supera_p95_aleatorio": bool(b["R_neta"] <= dev["control"]["p95"]),
              "un_ano_mas_de_la_mitad": bool(b["mejor_ano_pct"] is None or b["mejor_ano_pct"] > 0.5)}
    if holdout is not None:
        checks["negativa_en_holdout"] = bool(holdout["base"].get("R_neta", 0.0) < 0)
    if hi < 0:
        return "descartada", checks
    if b["n"] < 200:
        return "no concluyente", checks
    if any(checks.values()):
        return "descartada", checks
    return ("validada" if holdout is not None else "pendiente del holdout"), checks


def buy_and_hold(daily_close: pd.Series, sessions: pd.DatetimeIndex) -> dict:
    r = daily_close[(daily_close.index >= sessions[0]) & (daily_close.index <= sessions[-1])].pct_change().dropna()
    return {"sharpe": sharpe(r), "max_dd": float(drawdown(r).min()), "retorno_total": float((1 + r).prod() - 1)}
