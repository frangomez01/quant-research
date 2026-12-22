"""[033] Fase 0: cobertura de cada fuente, frecuencia de señales y comparación CFD-Yahoo.

No calcula el resultado de ninguna operación. La frecuencia se mide solo en el primer 80% de sesiones.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from qr.strategies.ict_smt_ifvg import (
    NY,
    align,
    daily_bias,
    entries,
    find_setups,
    session_of,
)

HOLDOUT = 0.20
RTH = 390
TOL = pd.Timedelta(minutes=2)


def active_contract(contracts: dict[str, pd.DataFrame]) -> pd.Series:
    """Vencimiento activo por sesión: el de mayor volumen en la sesión ANTERIOR, sin volver atrás.

    La primera sesión no tiene anterior y se descarta.
    """
    v = pd.DataFrame({k: d["volume"].groupby(session_of(d.index)).sum() for k, d in sorted(contracts.items())})
    best = v.fillna(0).idxmax(axis=1).shift(1).dropna()
    return best.astype(int).cummax().astype(str)


def join_active(contracts: dict[str, pd.DataFrame], active: pd.Series) -> pd.DataFrame:
    """Une las sesiones de cada contrato activo sin ajustar precios (nada cruza de sesión a sesión).

    Quita las velas de volumen 0: IBKR rellena con ellas los minutos sin operaciones.
    """
    parts = []
    for k, d in contracts.items():
        d = d[d["volume"] > 0]
        parts.append(d[active.reindex(session_of(d.index)).to_numpy() == k])
    return pd.concat(parts).sort_index()


def rth_counts(df: pd.DataFrame) -> pd.Series:
    """Velas por sesión entre las 9:30 y las 15:59 ET."""
    ny = df.index.tz_convert(NY)
    m = ny.hour * 60 + ny.minute
    keep = (m >= 570) & (m < 960)
    return pd.Series(1, index=session_of(df.index[keep])).groupby(level=0).sum()


def coverage(nq: pd.DataFrame, es: pd.DataFrame, trading_days: pd.DatetimeIndex) -> dict:
    """Huecos en horario regular sobre las velas comunes. `trading_days`: días con diario en Yahoo."""
    a, _ = align(nq, es)
    c = rth_counts(a)
    days = trading_days[(trading_days >= c.index[0]) & (trading_days <= c.index[-1])]
    half = c.between(180, 230)          # medias sesiones (cierre a las 13:00 o 13:15)
    full = c[~half & (c.index < c.index[-1])]
    return {"desde": str(c.index[0].date()), "hasta": str(c.index[-1].date()), "sesiones": len(c),
            "dias_sin_datos": len(days.difference(c.index)), "medias_sesiones": int(half.sum()),
            "sesiones_con_huecos": int((full < RTH).sum()), "sesiones_huecos_mayores_5pct": int((full < 0.95 * RTH).sum()),
            "minutos_rth_perdidos_pct": float(100 * (1 - full.sum() / (RTH * len(full)))) if len(full) else np.nan}


def in_window(t: pd.Series) -> pd.Series:
    ny = t.dt.tz_convert(NY)
    m = ny.dt.hour * 60 + ny.dt.minute
    return m.between(570, 689)


def frequency(nq: pd.DataFrame, es: pd.DataFrame, daily_close: pd.Series) -> dict:
    """Embudo de señales por año de 252 sesiones, sin tocar el holdout."""
    a, _ = align(nq, es)
    ses = rth_counts(a).index
    pre = ses[: int(np.floor(len(ses) * (1 - HOLDOUT)))]
    s = find_setups(nq[session_of(nq.index) <= pre[-1]], es[session_of(es.index) <= pre[-1]])
    s = s[s["session"].isin(pre)]
    bias = daily_bias(daily_close, pre)
    con, sin = entries(s, bias), entries(s, None)
    k = 252 / len(pre)
    smt_w = in_window(s["t_known"])
    return {"sesiones_medidas": len(pre), "smt_ano": len(s) * k, "smt_en_franja_ano": int(smt_w.sum()) * k,
            "con_fvg_en_franja_ano": int((smt_w & s["t_fvg"].notna()).sum()) * k,
            "ifvg_en_franja_ano": int(in_window(s["t_inversion"]).sum()) * k,
            "entradas_sin_bias_ano": len(sin) * k, "entradas_ano": len(con) * k, "entradas": len(con),
            "largos": int((con["side"] == 1).sum())}


def price_diff(a: pd.DataFrame, b: pd.DataFrame) -> dict:
    """Diferencias a - b en minutos comunes: nivel (base del futuro) y cambios de un minuto."""
    idx = a.index.intersection(b.index)
    ny = idx.tz_convert(NY)
    m = ny.hour * 60 + ny.minute
    idx = idx[(m >= 570) & (m < 960)]
    x, y = a.loc[idx], b.loc[idx]
    d = x["close"] - y["close"]
    cons = np.diff(idx.values) == np.timedelta64(1, "m")
    dx, dy = np.diff(x["close"])[cons], np.diff(y["close"])[cons]
    rng = lambda f: (f["high"] - f["low"]).median()
    by_day = d.groupby(session_of(idx))
    return {"minutos": len(idx), "sesiones": by_day.ngroups, "diferencia_mediana": float(d.median()),
            "diferencia_p5": float(d.quantile(0.05)), "diferencia_p95": float(d.quantile(0.95)),
            "dispersion_intradia_mediana": float(by_day.std().median()),
            "corr_cambios_1m": float(np.corrcoef(dx, dy)[0, 1]), "error_cambio_1m_mediano": float(np.median(np.abs(dx - dy))),
            "rango_vela_a": float(rng(x)), "rango_vela_b": float(rng(y))}


def match(a: pd.DataFrame, b: pd.DataFrame, col: str, tol: pd.Timedelta = TOL) -> int:
    """Señales de `a` emparejadas una a una con otra de `b` del mismo sentido a `tol` o menos."""
    n = 0
    for side in (1, -1):
        x = sorted(a.loc[(a["side"] == side) & a[col].notna(), col])
        y = sorted(b.loc[(b["side"] == side) & b[col].notna(), col])
        j = 0
        for t in x:
            while j < len(y) and y[j] < t - tol:
                j += 1
            if j < len(y) and y[j] <= t + tol:
                n += 1
                j += 1
    return n


def compare_signals(a: tuple, b: tuple) -> dict:
    """a, b = (NQ, ES) de dos fuentes. Se recortan a los minutos comunes a las cuatro series."""
    idx = a[0].index
    for d in (a[1], *b):
        idx = idx.intersection(d.index)
    A, B = (find_setups(x[0].loc[idx], x[1].loc[idx]) for x in (a, b))
    out = {}
    for name, col in (("smt", "t_pierce"), ("ifvg", "t_inversion"), ("entrada", "t_fill")):
        for scope in ("todas", "franja"):
            x, y = (s[s[col].notna()] for s in (A, B))
            if scope == "franja":
                x, y = x[in_window(x[col])], y[in_window(y[col])]
            m = match(x, y, col)
            out[f"{name}_{scope}"] = {
                "n_a": len(x), "n_b": len(y), "coinciden": m, "exactas": match(x, y, col, pd.Timedelta(0)),
                "pct_de_a": 100 * m / len(x) if len(x) else np.nan, "pct_de_b": 100 * m / len(y) if len(y) else np.nan}
    return out


def quality(df: pd.DataFrame) -> dict:
    """Errores de forma de las velas y congelación: velas planas en horario regular."""
    ny = df.index.tz_convert(NY)
    m = ny.hour * 60 + ny.minute
    r = df[(m >= 570) & (m < 960)]
    top, bottom = df[["open", "close"]].max(axis=1), df[["open", "close"]].min(axis=1)
    return {"velas": len(df), "duplicadas": int(df.index.duplicated().sum()),
            "ohlc_incoherente": int(((df["high"] < top - 1e-9) | (df["low"] > bottom + 1e-9)).sum()),
            "no_positivas": int((df[["open", "high", "low", "close"]] <= 0).any(axis=1).sum()),
            "planas_rth_pct": float(100 * (r["high"] == r["low"]).mean()),
            "salto_1m_max_pct_rth": float(100 * r["close"].pct_change().where(
                r.index.to_series().diff() == pd.Timedelta(minutes=1)).abs().max())}
