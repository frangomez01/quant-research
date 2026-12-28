"""[043] Comprar cada enero la acción del S&P 500 que más subió el año anterior (RESEARCH_LOG [043]).

Convención: `year` es el año en que se MANTIENE la acción; la ganadora se elige con los precios
de cierre de `year - 1`, así que toda la información existe antes de comprar.
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from qr.data.store import ROOT
from qr.validation.bootstrap import bootstrap_sharpe_diff
from qr.validation.report import to_jsonable
from qr.validation.stats import dsr, psr

RAW = ROOT / "data" / "raw" / "e043"
N_TRIALS = 128
FIRST, LAST = 1998, 2026
COST = 0.0010       # por lado, acciones
COST_SPY = 0.0002   # por lado
MIN_FEE = 1.0       # $ por orden
START_CAPITAL = 1000.0

# Ganadoras que Yahoo no permite calcular (deslistadas) o que el cálculo falla por miembros mal fechados.
# Clave: año de la subida. Fuentes en reports/e043_ganadora_anual.md.
PUBLISHED = {
    1997: "DELL", 1998: "DELL", 2000: "DYN", 2002: "PVN", 2003: "AV",
    2007: "NOV", 2008: "FDO", 2009: "XL", 2011: "COG",
}
# Rentabilidad de la ganadora en el año en que se mantiene, de cierre a cierre de año, donde Yahoo no tiene datos.
# (rentabilidad, incluye dividendos)
PUBLISHED_HOLD = {
    ("DELL", 1998): (292.75 / 84.00 - 1, True),       # sin dividendos
    ("DELL", 1999): (102.00 / 73.1875 - 1, True),     # sin dividendos
    ("DYN", 2001): (25.50 / 56.0625 - 1, False),
    ("PVN", 2003): (0.794, True),                     # sin dividendos
    ("AV", 2004): (17.20 / 12.94 - 1, True),          # sin dividendos
    ("FDO", 2009): (0.088, True),
    ("XL", 2010): (0.215, True),
    ("COG", 2012): (0.313, True),
}


def load():
    close = pd.read_parquet(RAW / "close.parquet")
    adj = pd.read_parquet(RAW / "adj.parquet")
    idx = close.index[close["SPY"].notna()]
    mem = pd.read_csv(RAW / "members.csv", parse_dates=["opt_in", "opt_out"])
    mem["symbol"] = mem["symbol"].str.replace(".", "-", regex=False)
    return close.loc[idx], adj.loc[idx], mem


def members_at(mem: pd.DataFrame, day: pd.Timestamp) -> list[str]:
    m = mem[(mem["opt_in"] <= day) & (mem["opt_out"].isna() | (mem["opt_out"] > day))]
    return sorted(m["symbol"].unique())


def year_ends(idx: pd.DatetimeIndex) -> dict[int, pd.Timestamp]:
    s = pd.Series(idx, index=idx)
    return s.groupby(s.index.year).max().to_dict()


def ranking(close: pd.DataFrame, mem: pd.DataFrame, year: int) -> pd.Series:
    """Rentabilidad en precio del año natural de los miembros al cierre, de mayor a menor.

    Exige precio en los dos cierres de año y cotización en al menos el 98 % de las sesiones.
    """
    ye = year_ends(close.index)
    a, b = ye[year - 1], ye[year]
    names = [s for s in members_at(mem, b) if s in close.columns]
    px = close.loc[a:b, names]
    ok = px.iloc[0].notna() & px.iloc[-1].notna() & (px.notna().mean() > 0.98)
    r = px.iloc[-1][ok] / px.iloc[0][ok] - 1
    return r.sort_values(ascending=False)


def hold_window(idx: pd.DatetimeIndex, year: int, mode: str = "first") -> tuple[pd.Timestamp, pd.Timestamp]:
    """mode 'first': primera sesión del año -> primera del siguiente. 'yearend': cierre a cierre de año."""
    ye = year_ends(idx)
    if mode == "yearend":
        return ye[year - 1], ye[year]
    a = idx[idx > ye[year - 1]][0]
    later = idx[idx > ye[year]]
    return a, later[0] if len(later) else idx[-1]


def hold_return(adj: pd.DataFrame, sym: str, a: pd.Timestamp, b: pd.Timestamp) -> float:
    """Retorno total entre a y b. Si deja de cotizar antes, el último precio queda en efectivo."""
    s = adj.loc[a:b, sym].dropna()
    return float(s.iloc[-1] / s.iloc[0] - 1) if len(s) else np.nan


def pick(close, mem, year: int, overrides: dict[int, str] | None = None) -> str:
    ov = PUBLISHED if overrides is None else overrides
    return ov.get(year) or ranking(close, mem, year).index[0]


def compound(gross: list[float], traded: list[bool], capital: float = START_CAPITAL,
             cost: float = COST, min_fee: float = MIN_FEE) -> pd.Series:
    """Valor al final de cada año. `traded[i]`: hay que vender lo anterior y comprar lo nuevo ese año.

    Cada orden cuesta max(cost * nominal, min_fee). La última posición se valora vendida.
    """
    v, out = capital, []
    for i, (g, t) in enumerate(zip(gross, traded)):
        if t:
            v -= max(cost * v, min_fee)                 # compra
        v *= 1 + g
        last = i == len(gross) - 1
        if last or traded[i + 1]:
            v -= max(cost * v, min_fee)                 # venta
        out.append(max(v, 0.0))
    return pd.Series(out)


def stats(value: pd.Series, rf: pd.Series, years: float, capital: float = START_CAPITAL) -> dict:
    prev = value.shift(1)
    prev.iloc[0] = capital
    r = value / prev - 1
    ex = r - rf.to_numpy()
    return {"final": float(value.iloc[-1]), "cagr": float((value.iloc[-1] / capital) ** (1 / years) - 1),
            "vol": float(r.std(ddof=1)), "sharpe": float(ex.mean() / ex.std(ddof=1)),
            "mean": float(r.mean()), "worst_year": float(r.min()), "returns": r, "excess": ex}


def daily_path(adj, picks: dict[int, str], mode="first") -> pd.Series:
    """Curva diaria sin costes para medir la caída. En los años sin precio diario se interpola de forma
    geométrica, así que ahí la caída real pudo ser mayor."""
    v, parts = 1.0, []
    for y, s in picks.items():
        a, b = hold_window(adj.index, y, mode)
        days = adj.loc[a:b].index
        if (s, y) in PUBLISHED_HOLD:
            g = 1 + PUBLISHED_HOLD[(s, y)][0]
            p = pd.Series(g ** np.linspace(0, 1, len(days)), index=days)
        else:
            p = adj.loc[a:b, s].ffill()
            p = p / p.iloc[0]
        parts.append(v * p.iloc[:-1] if y != max(picks) else v * p)
        v *= float(p.iloc[-1])
    return pd.concat(parts)


def max_dd(path: pd.Series) -> tuple[float, str, str]:
    dd = path / path.cummax() - 1
    low = dd.idxmin()
    return float(dd.min()), str(path[:low].idxmax().date()), str(low.date())


def random_control(adj, close, mem, years, rf, mode="first", n=10_000, seed=0) -> dict:
    """Una acción miembro al azar cada año, con los mismos costes. Solo miembros con precio en Yahoo."""
    rng = np.random.default_rng(seed)
    cols = []
    for y in years:
        a, b = hold_window(adj.index, y, mode)
        names = ranking(close, mem, y - 1).index
        px = adj.loc[a:b, names].ffill()
        g = (px.iloc[-1] / px.iloc[0] - 1).dropna().to_numpy()
        cols.append(rng.choice(g, n))
    g = np.column_stack(cols)
    net = (1 + g) * (1 - COST) ** 2 - 1
    T = years_len(adj.index, years, mode)
    cagr = np.prod(1 + net, axis=1) ** (1 / T) - 1
    ex = net - rf.to_numpy()
    return {"cagr": cagr, "sharpe": ex.mean(axis=1) / ex.std(axis=1, ddof=1)}


def years_len(idx, years, mode="first") -> float:
    a, b = hold_window(idx, years[0], mode)[0], hold_window(idx, years[-1], mode)[1]
    return (b - a).days / 365.25


def rf_by_year(close, years, mode="first") -> pd.Series:
    r = close["^IRX"].ffill() / 100
    out = []
    for y in years:
        a, b = hold_window(close.index, y, mode)
        out.append((1 + r.loc[a:b].mean()) ** ((b - a).days / 365.25) - 1)
    return pd.Series(out)


def evaluate(close, adj, mem, years, mode="first", overrides=None) -> dict:
    picks = {y: pick(close, mem, y - 1, overrides) for y in years}
    gross, gross10, spy = [], [], []
    for y, s in picks.items():
        a, b = hold_window(adj.index, y, mode)
        gross.append(PUBLISHED_HOLD[(s, y)][0] if (s, y) in PUBLISHED_HOLD else hold_return(adj, s, a, b))
        top = ranking(close, mem, y - 1).index[:10]
        gross10.append(float(np.mean([hold_return(adj, t, a, b) for t in top])))
        spy.append(hold_return(adj, "SPY", a, b))
    p = list(picks.values())
    traded = [i == 0 or p[i] != p[i - 1] for i in range(len(p))]
    rf, T = rf_by_year(close, years, mode), years_len(adj.index, years, mode)
    v1 = compound(gross, traded)
    v10 = compound(gross10, [True] * len(p), min_fee=0.0)
    vs = compound(spy, [True] + [False] * (len(p) - 1), cost=COST_SPY)
    return {"picks": picks, "gross": gross, "gross10": gross10, "spy_gross": spy, "years": T, "rf": rf,
            "a": stats(v1, rf, T), "b": stats(v10, rf, T), "spy": stats(vs, rf, T), "values": (v1, v10, vs)}


def spanish_tax(gain: float) -> float:
    """Cuota de la base del ahorro (IRPF 2025): 19/21/23/27/30 %."""
    tax, lo = 0.0, 0.0
    for hi, t in ((6e3, .19), (50e3, .21), (200e3, .23), (300e3, .27), (np.inf, .30)):
        tax += max(min(gain, hi) - lo, 0.0) * t
        lo = hi
    return tax


def after_tax(gross: list[float], traded: list[bool], capital: float = START_CAPITAL) -> float:
    """Valor final tras impuestos: se tributa al vender y las pérdidas compensan ganancias 4 años.

    Aproximación: escala de 2025 en todos los años, dividendos gravados como plusvalía, sin divisa.
    """
    v, basis, losses = capital, capital, []
    for i, (g, t) in enumerate(zip(gross, traded)):
        if t:
            basis = v
            v -= max(COST * v, MIN_FEE)
        v *= 1 + g
        if i == len(gross) - 1 or traded[i + 1]:
            v -= max(COST * v, MIN_FEE)
            gain = v - basis
            losses = [(y, x) for y, x in losses if i - y <= 4]
            if gain < 0:
                losses.append((i, -gain))
            else:
                rest = []
                for y, x in losses:
                    use = min(x, gain)
                    gain -= use
                    if x > use:
                        rest.append((y, x - use))
                losses = rest
                v -= spanish_tax(gain)
    return v


def ten_year_windows(e: dict, n: int = 10) -> pd.DataFrame:
    """Multiplicador del capital en cada ventana de `n` años, con coste proporcional (sin mínimo por orden)."""
    g, s, ys = 1 + np.array(e["gross"]), 1 + np.array(e["spy_gross"]), list(e["picks"])
    fee = (1 - COST) ** (2 * n)
    return pd.DataFrame([{"start": ys[i], "winner": g[i:i + n].prod() * fee, "spy": s[i:i + n].prod()}
                         for i in range(len(g) - n + 1)])


def net_path(path: pd.Series, e: dict, idx: pd.DatetimeIndex) -> pd.Series:
    """Curva diaria que arranca cada año en el capital neto con el que acabó el anterior."""
    v, parts = START_CAPITAL, []
    for y, end in zip(e["picks"], e["values"][0]):
        a, b = hold_window(idx, y)
        seg = path.loc[a:b] if y == LAST else path.loc[a:b].iloc[:-1]
        parts.append(seg / seg.iloc[0] * v)
        v = end
    out = pd.concat(parts)
    out.iloc[-1] = v
    return out


def by_start(e: dict) -> pd.DataFrame:
    """Resultado hasta el final según el año en que se empieza, con el mismo capital inicial."""
    ys, rows = list(e["picks"]), []
    p = list(e["picks"].values())
    for i, y in enumerate(ys):
        tr = [j == i or p[j] != p[j - 1] for j in range(i, len(p))]
        w = compound(e["gross"][i:], tr).iloc[-1]
        s = compound(e["spy_gross"][i:], [True] + [False] * (len(p) - i - 1), cost=COST_SPY).iloc[-1]
        rows.append({"start": y, "winner": w, "spy": s})
    return pd.DataFrame(rows)


def verdict(x: dict, spy: dict, seed: int = 0) -> dict:
    """Con un dato por año, los años se remuestrean sueltos (bloque medio 1)."""
    ex, bx = x["excess"], spy["excess"]
    d = bootstrap_sharpe_diff(ex, bx, 20_000, mean_block=1.0, periods=1, seed=seed)
    third = ex.iloc[-(len(ex) // 3):]
    out = {"dsr": dsr(ex, N_TRIALS), "psr0": psr(ex), "dsharpe": d,
           "sharpe_last_third": float(third.mean() / third.std(ddof=1))}
    out["pass"] = bool(out["dsr"] >= 0.95 and d["ci_low"] > 0 and out["sharpe_last_third"] > 0)
    return out


def run() -> dict:
    close, adj, mem = load()
    years = list(range(FIRST, LAST + 1))
    e = evaluate(close, adj, mem, years)
    p = list(e["picks"].values())
    traded = [i == 0 or p[i] != p[i - 1] for i in range(len(p))]
    path = daily_path(adj, e["picks"])
    spy_path = adj["SPY"].loc[path.index[0]:]
    ctl = random_control(adj, close, mem, years, e["rf"])
    ye = evaluate(close, adj, mem, years, "yearend")
    snd = evaluate(close, adj, mem, years, overrides={**PUBLISHED, 2025: "SNDK"})
    to23 = evaluate(close, adj, mem, [y for y in years if y <= 2023])

    def cagr_without(drop):
        g = [x for i, x in enumerate(e["gross"]) if i not in drop]
        return float(compound(g, [True] * len(g)).iloc[-1])

    order = np.argsort(e["gross"])
    st, w10 = by_start(e), ten_year_windows(e)
    diff = np.array(e["gross"]) - np.array(e["spy_gross"])
    keep = ("final", "cagr", "vol", "sharpe", "mean", "worst_year")
    short = lambda s: {k: s[k] for k in keep}
    out = {
        "end": str(close.index[-1].date()), "years": e["years"], "n_trials": N_TRIALS,
        "a": short(e["a"]), "b": short(e["b"]), "spy": short(e["spy"]),
        "verdict_a": verdict(e["a"], e["spy"]), "verdict_b": verdict(e["b"], e["spy"]),
        "max_dd_a": max_dd(path), "max_dd_spy": max_dd(spy_path),
        "years_beating_spy": int((diff > 0).sum()), "n_years": len(diff),
        "median_gross_a": float(np.median(e["gross"])), "median_gross_spy": float(np.median(e["spy_gross"])),
        "without_best": cagr_without({order[-1]}), "without_best2": cagr_without({order[-1], order[-2]}),
        "without_worst": cagr_without({order[0]}),
        "best_years": [years[i] for i in order[-2:]], "worst_years": [years[i] for i in order[:2]],
        "starts_beating_spy": int((st.winner > st.spy).sum()),
        "ten_year": {"n": len(w10), "beat_spy": int((w10.winner > w10.spy).sum()),
                     "lose_money": int((w10.winner < 1).sum())},
        "control": {"cagr_pct": float((ctl["cagr"] < e["a"]["cagr"]).mean()),
                    "sharpe_pct": float((ctl["sharpe"] < e["a"]["sharpe"]).mean()),
                    "cagr_median": float(np.median(ctl["cagr"])), "sharpe_median": float(np.median(ctl["sharpe"])),
                    "cagr_p95": float(np.percentile(ctl["cagr"], 95))},
        "yearend": {k: short(ye[k]) for k in ("a", "b", "spy")},
        "sandisk_2025": short(snd["a"]),
        "to_2023": {k: short(to23[k]) for k in ("a", "b", "spy")},
        "after_tax": {"winner": after_tax(e["gross"], traded),
                      "spy": after_tax(e["spy_gross"], [True] + [False] * (len(p) - 1))},
    }
    tab = pd.DataFrame({"year": years, "winner": p, "gross": e["gross"], "spy": e["spy_gross"],
                        "top10": e["gross10"], "value": e["values"][0], "value_top10": e["values"][1],
                        "value_spy": e["values"][2],
                        "published": [(s, y) in PUBLISHED_HOLD for y, s in e["picks"].items()]})
    rep = ROOT / "reports"
    tab.round(4).to_csv(rep / "e043_anual.csv", index=False)
    st.round(1).to_csv(rep / "e043_por_inicio.csv", index=False)
    (rep / "e043_ganadora_anual.json").write_text(
        json.dumps(to_jsonable(out), indent=2, ensure_ascii=False), encoding="utf-8")
    plot(net_path(path, e, adj.index), spy_path, rep / "figures" / "e043_ganadora_anual.png")
    return out


def plot(path: pd.Series, spy: pd.Series, file) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(10, 5.2))
    w, s = path, spy / spy.iloc[0] * START_CAPITAL
    for x, c, name in ((w, "#c2410c", "Ganadora del año anterior"), (s, "#1d4ed8", "SPY")):
        ax.plot(x.index, x, color=c, lw=1.6)
        ax.annotate(f"{name}\n{x.iloc[-1]:,.0f} $".replace(",", "."), (x.index[-1], x.iloc[-1]), xytext=(6, 0),
                    textcoords="offset points", color=c, va="center", fontsize=9)
    low = (w / w.cummax() - 1).idxmin()
    ax.annotate(f"{w[low]:.0f} $ en {low.year}", (low, w[low]), xytext=(0, -16),
                textcoords="offset points", ha="center", fontsize=9)
    ax.set_yscale("log")
    ax.set_ylim(25, 120_000)
    ax.set_yticks([100, 1000, 10_000], ["100 $", "1.000 $", "10.000 $"])
    ax.set_title("1.000 $ desde enero de 1998, con costes (escala logarítmica)", loc="left", fontsize=11)
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", alpha=0.25)
    ax.margins(x=0.01)
    fig.subplots_adjust(right=0.80, left=0.08)
    file.parent.mkdir(exist_ok=True)
    fig.savefig(file, dpi=150)
    plt.close(fig)
