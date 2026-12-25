"""Informe mensual de paper trading: backtest frente a ejecución (fase 6, protocolo en RESEARCH_LOG [016]).

Mide lo que el protocolo dice que se puede medir en pocos meses, no el edge:
1. Señal: la del diario (cierres de IBKR) frente a la que da el backtest con los cierres ajustados de Yahoo.
2. Deslizamiento: precio de cada ejecución MOC frente al cierre oficial de ese día, en pb (positivo = coste).
3. Comisiones: total y en pb del nocional negociado.
4. Seguimiento: variación del NetLiq de la cuenta frente a la del modelo del backtest (L× SPY con
   financiación RF + 1,5 % sobre lo prestado) entre las mismas fechas del diario. La diferencia junta
   deslizamiento, comisiones, coste real del margen, intereses de la caja y la banda de reajuste.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

FIN_SPREAD = 0.015  # financiación supuesta en el backtest: RF + 1,5 %


def load_journal(path: Path) -> pd.DataFrame:
    j = pd.read_csv(path)
    j["date"] = pd.to_datetime(j["date"])
    return j.sort_values("date").drop_duplicates("date", keep="last").reset_index(drop=True)


def load_fills(path: Path) -> pd.DataFrame:
    if not Path(path).exists():
        return pd.DataFrame(columns=["exec_id", "time", "side", "shares", "price", "commission", "date"])
    f = pd.read_csv(path)
    t = pd.to_datetime(f["time"], utc=True)
    f["date"] = t.dt.tz_convert("America/New_York").dt.tz_localize(None).dt.normalize()
    return f


def backtest_signal(adj_close: pd.Series, dates: pd.DatetimeIndex, n: int = 200) -> pd.Series:
    """Señal del backtest para ejecutar en cada fecha: cierre ajustado de la sesión anterior > SMA n."""
    sma = adj_close.rolling(n).mean()
    sig = (adj_close > sma).astype(int).where(sma.notna())
    prev = sig.shift(1)  # la señal que se ejecuta en t usa el cierre de t-1
    return prev.reindex(dates)


def slippage(fills: pd.DataFrame, close: pd.Series) -> pd.DataFrame:
    """pb por ejecución frente al cierre oficial (sin ajustar) del día; positivo = peor que el cierre."""
    if fills.empty:
        return fills.assign(close=[], slip_bps=[], notional=[])
    f = fills.copy()
    f["close"] = close.reindex(f["date"]).to_numpy()
    sign = np.where(f["side"].str.upper().str.startswith("B"), 1.0, -1.0)
    f["slip_bps"] = sign * (f["price"] / f["close"] - 1) * 1e4
    f["notional"] = f["shares"].abs() * f["price"]
    return f


def model_return(adj_close: pd.Series, rf_annual: pd.Series, lev: pd.Series) -> pd.Series:
    """Retorno diario del modelo del backtest con el apalancamiento `lev` vigente cada día (decidido el día anterior)."""
    r = adj_close.pct_change()
    rf = rf_annual.reindex(r.index).ffill().fillna(0.0)
    dt = r.index.to_series().diff().dt.days.fillna(1) / 365.0
    borrow = (lev - 1).clip(lower=0)
    cash = (1 - lev).clip(lower=0)
    return lev * r - borrow * (rf + FIN_SPREAD) * dt + cash * rf * dt


def monthly(journal: pd.DataFrame, fills: pd.DataFrame, adj_close: pd.Series, close: pd.Series,
            rf_annual: pd.Series, month: str, leverage: float = 2.0) -> dict:
    """Resumen de un mes (AAAA-MM). Las series de precios deben cubrir al menos 201 sesiones antes del mes."""
    per = pd.Period(month, "M")
    jm = journal[journal["date"].dt.to_period("M") == per].copy()
    fm = fills[fills["date"].dt.to_period("M") == per] if not fills.empty else fills
    out: dict = {"mes": month, "sesiones_en_diario": len(jm)}
    if jm.empty:
        return out
    bt = backtest_signal(adj_close, pd.DatetimeIndex(jm["date"]))
    jm["senal_bt"] = bt.to_numpy()
    mism = jm[jm["senal_bt"].notna() & (jm["signal"] != jm["senal_bt"])]
    out["senal"] = {"coinciden": int(len(jm) - len(mism)), "difieren": mism["date"].dt.date.astype(str).tolist()}
    s = slippage(fm, close)
    out["ejecuciones"] = len(s)
    if len(s):
        w = s["notional"] / s["notional"].sum()
        out["deslizamiento_bps"] = {"medio_ponderado": float((w * s["slip_bps"]).sum()),
                                    "max": float(s["slip_bps"].max()), "min": float(s["slip_bps"].min())}
        com = float(s["commission"].fillna(0).sum())
        out["comisiones"] = {"total_usd": com, "bps_nocional": float(com / s["notional"].sum() * 1e4)}
    # seguimiento: del primer al último registro del mes (NetLiq a la hora de la decisión, ~15:30 ET)
    if len(jm) >= 2:
        d0, d1 = jm["date"].iloc[0], jm["date"].iloc[-1]
        lev = pd.Series(leverage * bt.reindex(adj_close.index).ffill().fillna(0).to_numpy(), index=adj_close.index)
        mr = model_return(adj_close, rf_annual, lev).loc[d0:d1].iloc[1:]
        paper = float(jm["netliq"].iloc[-1] / jm["netliq"].iloc[0] - 1)
        model = float((1 + mr).prod() - 1)
        out["seguimiento"] = {"desde": str(d0.date()), "hasta": str(d1.date()), "paper": paper, "modelo": model,
                              "diferencia": paper - model}
    return out


def to_markdown(r: dict) -> str:
    lines = [f"# Paper SMA200 2× — {r['mes']}", "", f"- Sesiones en el diario: {r['sesiones_en_diario']}"]
    if "senal" in r:
        d = r["senal"]
        lines.append(f"- Señal: coincide con el backtest en {d['coinciden']} sesiones"
                     + (f"; difiere en {', '.join(d['difieren'])}" if d["difieren"] else "; ninguna diferencia"))
    lines.append(f"- Ejecuciones: {r.get('ejecuciones', 0)}")
    if "deslizamiento_bps" in r:
        s = r["deslizamiento_bps"]
        lines.append(f"- Deslizamiento frente al cierre: {s['medio_ponderado']:+.1f} pb de media ponderada "
                     f"(de {s['min']:+.1f} a {s['max']:+.1f}); el backtest supone el cierre exacto más los costes de `costs.py`")
        c = r["comisiones"]
        lines.append(f"- Comisiones: {c['total_usd']:.2f} USD ({c['bps_nocional']:.2f} pb del nocional)")
    if "seguimiento" in r:
        t = r["seguimiento"]
        lines.append(f"- Seguimiento {t['desde']} → {t['hasta']}: paper {t['paper']:+.2%}, modelo {t['modelo']:+.2%}, "
                     f"diferencia {t['diferencia']:+.2%} (deslizamiento, comisiones, margen real, banda de reajuste)")
    lines += ["", ("Con 5-7 cambios de señal al año, unos meses de paper no dicen nada del edge; "
                   "esto solo valida la ejecución ([016]).")]
    return "\n".join(lines) + "\n"
