"""[007] Opciones con riesgo definido: backtest proxy con índices Cboe (pre-registro en RESEARCH_LOG [007]).

Cada ficha de ideas/options/ tiene un índice Cboe como proxy. Aquí se le cobran costes encima
(los índices son brutos) y se compara con buy & hold de SPY (retorno total) en el mismo periodo.

Convenciones:
- Fechas de roll: tercer viernes de cada mes (o el último día con dato anterior).
- Coste por roll = 2 (abrir y cerrar) × patas × coste_por_pata (pb del nocional del subyacente)
  × nocional_relativo (nocional SPX por unidad de valor del índice). Se cobra el día del roll.
- 007e (filtro VRP): con datos hasta el cierre del día ANTERIOR al roll, se opera el mes solo
  si VIX/100 > vol realizada de SPY a 21 días (anualizada). Si no, el mes rinde rf.
  Aproximación: el retorno del propio día de roll se asigna al periodo anterior.
- Métricas sobre retornos mensuales (fin de mes): menos ruido de las marcas intradía a mid.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from qr.backtest.engine import BacktestResult, rf_per_period
from qr.backtest.metrics import drawdown
from qr.data import load_prices, load_rf
from qr.data.cboe import download_cboe, load_cboe, sampling_days
from qr.data.store import DATA_DIR, ROOT
from qr.validation import validate
from qr.validation.bootstrap import bootstrap_sharpe_diff
from qr.validation.report import to_jsonable

REPORTS_DIR = ROOT / "reports"
N_TRIALS = 18  # 13 previas + 5 fichas de [007]
COST_BPS = {"base": 1.0, "estres": 3.0}
GATE_DD_RATIO = 0.8
MAX_GAP_DAYS = 15      # hueco mayor que esto = la serie no es diaria ahí: se empieza después
MAX_DIVERGENCE = 0.10  # distancia de r_índice a [0, r_SPY] por encima = discontinuidad de nivel (error de datos)
WARN_DIVERGENCE = 0.05


@dataclass(frozen=True)
class Spec:
    id: str
    name: str
    index: str
    legs: int                     # patas por roll mensual
    notional: float = 1.0         # nocional SPX / valor del índice
    quarterly_extra_legs: int = 0 # patas que solo ruedan en mar/jun/sep/dic
    vrp_filter: bool = False


SPECS = [
    Spec("007a", "Put spread vendido (proxy PUT)", "PUT", legs=1),
    Spec("007b", "Covered call 30 delta (proxy BXMD)", "BXMD", legs=1),
    # CNDR: cuenta en T-bills = 10 × pérdida máxima; con alas de ~6% del SPX, nocional ≈ 1/(10·0,06)
    Spec("007c", "Iron condor 20/5 delta (proxy CNDR)", "CNDR", legs=4, notional=1.7),
    Spec("007d", "Collar 95-110 (proxy CLL)", "CLL", legs=1, quarterly_extra_legs=1),
    Spec("007e", "Put spread con filtro VRP (proxy PUT)", "PUT", legs=1, vrp_filter=True),
]
CBOE_SYMBOLS = sorted({s.index for s in SPECS} | {"VIX"})


def roll_dates(index: pd.DatetimeIndex) -> pd.DatetimeIndex:
    """Tercer viernes de cada mes, llevado al último día disponible <= esa fecha."""
    months = pd.period_range(index.min(), index.max(), freq="M")
    out = []
    for m in months:
        first = m.start_time
        third_friday = first + pd.Timedelta(days=(4 - first.weekday()) % 7 + 14)
        avail = index[index <= third_friday]
        if len(avail) and avail[-1] >= first:
            out.append(avail[-1])
    return pd.DatetimeIndex(sorted(set(out)))


def realized_vol(close: pd.Series, window: int = 21) -> pd.Series:
    return np.log(close).diff().rolling(window).std() * np.sqrt(252)


def vrp_signal(vix: pd.Series, spy_close: pd.Series, rolls: pd.DatetimeIndex) -> pd.Series:
    """True = vender ese mes. Usa el cierre del día anterior a cada roll (sin look-ahead)."""
    vrp = (vix / 100 - realized_vol(spy_close)).dropna()
    out = {}
    for r in rolls:
        prev = vrp.loc[:r - pd.Timedelta(days=1)]
        if len(prev):
            out[r] = bool(prev.iloc[-1] > 0)
    return pd.Series(out, dtype=bool)


def strategy_daily(level: pd.Series, rf_annual, spec: Spec, cost_bps: float,
                   signal: pd.Series | None = None) -> BacktestResult:
    level = level.dropna()
    r = level.pct_change().iloc[1:]
    idx = r.index
    rf = rf_per_period(level.index, rf_annual).reindex(idx).fillna(0.0)
    rolls = roll_dates(level.index)
    rolls = rolls[rolls >= idx[0]]

    # peso por periodo: decide en cada roll, aplica desde el día siguiente
    w = pd.Series(np.nan, index=idx)
    for d in rolls:
        on = 1.0 if signal is None else float(signal.get(d, False))
        nxt = idx[idx > d]
        if len(nxt):
            w.loc[nxt[0]] = on
    w = w.ffill()
    first = w.first_valid_index()
    r, rf, w = r.loc[first:], rf.loc[first:], w.loc[first:]

    legs = pd.Series(float(spec.legs), index=rolls)
    legs[rolls.month.isin([3, 6, 9, 12])] += spec.quarterly_extra_legs
    w_new = w.shift(-1).reindex(rolls).fillna(0.0)  # posición que se abre en ese roll
    cost = (2 * legs * cost_bps / 1e4 * spec.notional * w_new).reindex(r.index).fillna(0.0)

    gross = w * r + (1 - w) * rf
    net = gross - cost
    return BacktestResult(net, gross, cost, (cost > 0).astype(float), w.to_frame(spec.index), rf,
                          periods=252, meta={"id": spec.id})


def to_monthly(res: BacktestResult) -> BacktestResult:
    def comp(x):
        return (1 + x).groupby(x.index.to_period("M")).prod() - 1

    def stamp(x):
        x.index = x.index.to_timestamp("M")
        return x

    ret, gross = stamp(comp(res.returns)), stamp(comp(res.gross))
    rf = stamp(comp(res.rf))
    cost = stamp(res.costs.groupby(res.costs.index.to_period("M")).sum())
    turn = stamp(res.turnover.groupby(res.turnover.index.to_period("M")).sum())
    w = res.weights.groupby(res.weights.index.to_period("M")).mean()
    w.index = w.index.to_timestamp("M")
    return BacktestResult(ret, gross, cost, turn, w, rf, periods=12, meta=dict(res.meta))


def tail_stats(m: pd.Series) -> dict:
    """Colas sobre retornos mensuales."""
    m = m.dropna()
    q = m.quantile(0.05)
    dd = drawdown(m)
    trough = dd.idxmin()
    after = dd.loc[trough:]
    rec = after[after >= 0]
    return {
        "worst_month": float(m.min()), "worst_month_date": str(m.idxmin().date()),
        "cvar5_month": float(-m[m <= q].mean()),
        "skew_month": float(m.skew()), "max_dd": float(dd.min()), "max_dd_trough": str(trough.date()),
        "months_to_recover": int(len(after.loc[:rec.index[0]]) - 1) if len(rec) else None,
    }


def vol_matched_dd(m: pd.Series, rf: pd.Series, target_vol: float) -> float:
    """MaxDD si se escala el exceso de retorno a la vol del benchmark (diagnóstico de riesgo por unidad)."""
    ex = m - rf
    k = target_vol / (ex.std(ddof=1) * np.sqrt(12))
    return float(drawdown(rf + k * ex).min())


EPISODES = {"2008 (oct07-feb09)": ("2007-10", "2009-02"), "2020 (feb-mar)": ("2020-02", "2020-03"),
            "2022": ("2022-01", "2022-12"), "2018 (volmageddon feb + Q4)": ("2018-01", "2018-12")}


def episode_returns(m: pd.Series) -> dict:
    out = {}
    for k, (a, b) in EPISODES.items():
        x = m.loc[a:b]
        out[k] = float((1 + x).prod() - 1) if len(x) else None
    return out


def clean_level(level: pd.Series, spy: pd.Series, name: str = "") -> tuple[pd.Series, dict]:
    """Control de calidad de un índice Cboe frente a SPY (añadido tras la primera ejecución, ver [007]).

    1. Huecos: se empieza tras el último hueco > MAX_GAP_DAYS días naturales (PUT solo es diario desde 2007).
    2. Discontinuidades: con delta entre 0 y 1 y sin apalancamiento, el retorno diario debe caer cerca
       del intervalo [0, r_SPY]. Si se aleja más de MAX_DIVERGENCE se trata como salto de nivel y ese
       retorno se pone a 0. Solo para índices de estrategia: el VIX no se limpia.
       Entre WARN_DIVERGENCE y MAX_DIVERGENCE solo se avisa.
    """
    level = level.dropna()
    gaps = level.index.to_series().diff().dt.days
    big = gaps[gaps > MAX_GAP_DAYS]
    if len(big):
        level = level.loc[big.index[-1]:]
    r = level.pct_change()
    rs = spy.pct_change().reindex(r.index)
    lo, hi = np.minimum(rs, 0.0), np.maximum(rs, 0.0)
    div = np.maximum(lo - r, r - hi).clip(lower=0.0)
    bad = div[div > MAX_DIVERGENCE].index
    warn = div[(div > WARN_DIVERGENCE) & (div <= MAX_DIVERGENCE)].index
    info = {"start": str(level.index[0].date()), "gaps_trimmed": len(big),
            "jumps_neutralized": [f"{d.date()} índice {r.loc[d]:+.1%} vs SPY {rs.loc[d]:+.1%}" for d in bad],
            "warnings": [f"{d.date()} índice {r.loc[d]:+.1%} vs SPY {rs.loc[d]:+.1%}" for d in warn]}
    if len(bad):
        r.loc[bad] = 0.0
        level = level.iloc[0] * (1 + r.fillna(0.0)).cumprod()
    return level, info


def evaluate(levels: pd.DataFrame, spy: pd.Series, rf_annual: pd.Series, n_boot: int = 2000) -> dict:
    spy = spy.dropna()
    quality = {}
    for c in [c for c in levels if c != "VIX"]:
        clean, info = clean_level(levels[c], spy, c)
        quality[c] = info
        levels = levels.drop(columns=c).join(clean.rename(c), how="outer")
        if sampling_days(clean) > 3:
            raise ValueError(f"{c}: sigue sin ser diario tras limpiar")
    bench_d = spy.pct_change().iloc[1:]
    results = {}
    for spec in SPECS:
        level = levels[spec.index].dropna()
        signal = None
        if spec.vrp_filter:
            rolls = roll_dates(level.index)
            signal = vrp_signal(levels["VIX"].dropna(), spy, rolls)
            level = level.loc[signal.index.min():]
        start = max(level.index[0], spy.index[0])
        level = level.loc[start:]
        out = {"spec": spec.__dict__, "costs": {}}
        for scen, c in COST_BPS.items():
            s = to_monthly(strategy_daily(level, rf_annual, spec, c, signal))
            # benchmark en EXACTAMENTE los mismos meses
            b_d = bench_d.loc[s.returns.index[0].to_period("M").start_time:]
            b_rf = rf_per_period(spy.index, rf_annual).reindex(b_d.index).fillna(0.0)
            b = to_monthly(BacktestResult(b_d, b_d, b_d * 0, b_d * 0, b_d.to_frame("SPY") * 0 + 1, b_rf))
            common = s.returns.index.intersection(b.returns.index)
            s, b = s.slice(common[0], common[-1]), b.slice(common[0], common[-1])
            v = validate(s, b, n_trials=N_TRIALS, n_boot=n_boot)
            v["benchmark_summary"] = b.summary()
            v["tails"] = tail_stats(s.returns)
            v["benchmark_tails"] = tail_stats(b.returns)
            v["dd_ratio_vs_bench"] = v["summary"]["max_dd"] / v["benchmark_summary"]["max_dd"]
            v["vol_matched_max_dd"] = vol_matched_dd(s.returns, s.rf, v["benchmark_summary"]["vol"])
            v["episodes"] = episode_returns(s.returns)
            v["benchmark_episodes"] = episode_returns(b.returns)
            v["exposure"] = float(s.weights.mean().iloc[0])
            v["cost_drag_annual"] = float(s.costs.sum() / (len(s.returns) / 12))
            out["costs"][scen] = v
            if scen == "estres":
                ok = (v["vs_benchmark"]["diff"] >= 0 and v["dd_ratio_vs_bench"] <= GATE_DD_RATIO
                      and v["tails"]["cvar5_month"] <= v["benchmark_tails"]["cvar5_month"])
                out["gate_paper"] = "PASA" if ok else "NO PASA"
            if not (v["exposure"] > 0 and np.isfinite(v["summary"]["sharpe"])):
                raise ValueError(f"{spec.id}: exposición {v['exposure']:.2f} o Sharpe no finito: revisa los datos")
            out[f"monthly_{scen}"] = s.returns
        out["monthly_bench"] = b.returns
        results[spec.id] = out
    results["_data_quality"] = quality
    # 007e se juzga también contra 007a en los mismos meses (el filtro debe aportar)
    a, e = results["007a"]["monthly_estres"], results["007e"]["monthly_estres"]
    common = a.index.intersection(e.index)
    results["007e"]["vs_007a"] = {
        "period": [str(common[0].date()), str(common[-1].date())],
        **bootstrap_sharpe_diff(e.loc[common], a.loc[common], n_boot, mean_block=6, periods=12),
        "max_dd_007e": float(drawdown(e.loc[common]).min()),
        "max_dd_007a": float(drawdown(a.loc[common]).min()),
    }
    return results


def _strategies(results: dict):
    return [(k, r) for k, r in results.items() if not k.startswith("_")]


def print_report(results: dict) -> None:
    q = results.pop("_data_quality", {})
    for c, info in q.items():
        if info["gaps_trimmed"] or info["jumps_neutralized"] or info["warnings"]:
            print(f"DATOS {c}: desde {info['start']}, huecos recortados {info['gaps_trimmed']}, "
                  f"saltos anulados {info['jumps_neutralized']}, avisos {info['warnings']}")
    results["_data_quality"] = q
    print()
    print(f"N global = {N_TRIALS}. Benchmark: SPY buy & hold (retorno total), mismos meses.")
    print("Métricas mensuales. Sharpe en exceso de rf. Costes 'estres' = 3 pb por pata y transacción.\n")
    hdr = f"{'id':5s} {'proxy':5s} {'desde':8s} {'CAGR':>6s} {'Vol':>6s} {'Sharpe':>6s} {'B&H':>5s} {'ΔSh IC95%':>16s} {'DSR':>5s} {'MaxDD':>7s} {'B&H':>7s} {'peor mes':>8s} {'CVaR5':>6s} {'gate':>8s}"
    print(hdr)
    for k, r in _strategies(results):
        v = r["costs"]["estres"]
        S, B, vb, T = v["summary"], v["benchmark_summary"], v["vs_benchmark"], v["tails"]
        print(f"{k:5s} {r['spec']['index']:5s} {S['start'][:7]:8s} {S['cagr']:6.1%} {S['vol']:6.1%} {S['sharpe']:6.2f} "
              f"{B['sharpe']:5.2f} [{vb['ci_low']:+.2f},{vb['ci_high']:+.2f}] {v['dsr']:5.2f} {S['max_dd']:7.1%} "
              f"{B['max_dd']:7.1%} {T['worst_month']:8.1%} {T['cvar5_month']:6.1%} {r['gate_paper']:>8s}")
    print("\nCon costes base (1 pb): Sharpe / veredicto primario")
    for k, r in _strategies(results):
        v = r["costs"]["base"]
        print(f"  {k}: Sharpe {v['summary']['sharpe']:.2f}  ΔSh {v['vs_benchmark']['diff']:+.2f}  {v['verdict']}")
    print("\nColas y episodios (costes estrés):")
    for k, r in _strategies(results):
        v = r["costs"]["estres"]
        T, E, BE = v["tails"], v["episodes"], v["benchmark_episodes"]
        eps = "  ".join(f"{n.split(' ')[0]} {E[n]:+.1%}/{BE[n]:+.1%}" for n in E if E[n] is not None)
        print(f"  {k}: peor mes {T['worst_month_date'][:7]}, valle DD {T['max_dd_trough'][:7]}, "
              f"recupera en {T['months_to_recover']} meses, skew {T['skew_month']:.2f}, "
              f"MaxDD a vol de B&H {v['vol_matched_max_dd']:.1%}, exposición {v['exposure']:.2f}")
        print(f"        episodios estrategia/B&H: {eps}")
    x = results["007e"]["vs_007a"]
    print(f"\n007e vs 007a ({x['period'][0][:7]} -> {x['period'][1][:7]}): ΔSharpe {x['diff']:+.2f} "
          f"IC95% [{x['ci_low']:+.2f}, {x['ci_high']:+.2f}], MaxDD {x['max_dd_007e']:.1%} vs {x['max_dd_007a']:.1%}")


def run(data_dir: Path = DATA_DIR, reports_dir: Path = REPORTS_DIR, download: bool = False,
        n_boot: int = 2000) -> int:
    if download:
        download_cboe(CBOE_SYMBOLS, data_dir)
    levels = load_cboe(CBOE_SYMBOLS, data_dir)
    spy = load_prices(["SPY"], data_dir=data_dir)["SPY"]
    rf = load_rf(data_dir)
    results = evaluate(levels, spy, rf, n_boot=n_boot)
    print_report(results)

    reports_dir.mkdir(parents=True, exist_ok=True)
    monthly = {}
    for k, r in _strategies(results):
        monthly[k] = r.pop("monthly_estres")
        r.pop("monthly_base")
        monthly[f"bench_{k}"] = r.pop("monthly_bench")
    pd.DataFrame(monthly).to_csv(reports_dir / "e007_options_proxy_monthly.csv")
    path = reports_dir / "e007_options_proxy.json"
    path.write_text(json.dumps(to_jsonable(results), indent=2, default=str))
    print(f"\nOK -> {path}")
    return 0
