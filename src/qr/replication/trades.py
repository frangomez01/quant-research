"""Backtest por operaciones sobre barras diarias.

Una operación es una fila con:
- entry_date, entry_px: día y precio de entrada (precio ajustado por dividendos si el instrumento lo está).
- exit_date, exit_px: día y precio de salida.
- side: +1 largo, -1 corto.
- entry_at_close: True si se entra al cierre de entry_date (ese día no aporta retorno de mercado).

Retorno diario con posición del 100% del capital:
- día de entrada: close/entry_px - 1 (0 si se entra al cierre)
- días intermedios: close/close_anterior - 1
- día de salida: exit_px/close_anterior - 1 (o exit_px/entry_px - 1 si entra y sale el mismo día)
El capital sin posición de una noche a la siguiente rinde rf. El coste (bps por lado) se cobra el día
de la entrada y el de la salida. `financing_annual` es un coste extra por noche con posición abierta,
para el escenario CFD (rf + diferencial; el rf ya se pierde al no estar en liquidez).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

TRADE_COLUMNS = ["entry_date", "entry_px", "exit_date", "exit_px", "side", "entry_at_close"]


def empty_trades() -> pd.DataFrame:
    return pd.DataFrame({c: pd.Series(dtype=t) for c, t in
                         zip(TRADE_COLUMNS, ["datetime64[ns]", float, "datetime64[ns]", float, int, bool])})


def _check(trades: pd.DataFrame, index: pd.DatetimeIndex) -> None:
    missing = set(TRADE_COLUMNS) - set(trades.columns)
    if missing:
        raise ValueError(f"faltan columnas: {missing}")
    if (trades["exit_date"] < trades["entry_date"]).any():
        raise ValueError("operación que sale antes de entrar")
    if not trades["entry_date"].isin(index).all() or not trades["exit_date"].isin(index).all():
        raise ValueError("fechas de operación fuera del calendario de precios")
    t = trades.sort_values("entry_date")
    if (t["entry_date"].iloc[1:].to_numpy() < t["exit_date"].iloc[:-1].to_numpy()).any():
        raise ValueError("operaciones solapadas: el backtest supone una posición como máximo")


def trades_to_daily(trades: pd.DataFrame, close: pd.Series, cost_bps: float = 0.0,
                    rf_daily: pd.Series | None = None, financing_annual: float = 0.0) -> pd.DataFrame:
    """Columnas: ret (neto), gross (sin costes ni financiación), cost, held (día con retorno de mercado),
    overnight (posición abierta al cierre)."""
    idx = close.index
    _check(trades, idx)
    C = close.to_numpy(dtype=float)
    n = len(idx)
    mkt = np.zeros(n); cost = np.zeros(n)
    held = np.zeros(n, dtype=bool); over = np.zeros(n, dtype=bool)
    for tr in trades.itertuples(index=False):
        i0, i1, s = idx.get_loc(tr.entry_date), idx.get_loc(tr.exit_date), tr.side
        if i0 == i1:
            mkt[i0] += s * (tr.exit_px / tr.entry_px - 1)
            held[i0] = True
        else:
            mkt[i0] += s * (C[i0] / tr.entry_px - 1)
            held[i0] |= not tr.entry_at_close
            if i1 > i0 + 1:
                mkt[i0 + 1:i1] += s * (C[i0 + 1:i1] / C[i0:i1 - 1] - 1)
            mkt[i1] += s * (tr.exit_px / C[i1 - 1] - 1)
            held[i0 + 1:i1 + 1] = True
            over[i0:i1] = True
        cost[i0] += cost_bps / 1e4
        cost[i1] += cost_bps / 1e4
    days = np.r_[0, np.diff(idx.values).astype("timedelta64[D]").astype(float)]
    prev_over = np.r_[False, over[:-1]]
    rf = (np.zeros(n) if rf_daily is None
          else rf_daily.reindex(idx).fillna(0.0).to_numpy(dtype=float))
    cash = np.where(prev_over, 0.0, rf)
    fin = np.where(prev_over, financing_annual * days / 365.0, 0.0)
    gross = mkt + cash
    out = pd.DataFrame({"ret": gross - cost - fin, "gross": gross, "cost": cost + fin,
                        "held": held, "overnight": over}, index=idx)
    return out.iloc[1:]  # el primer día no tiene retorno


def trade_returns(trades: pd.DataFrame, cost_bps: float = 0.0, financing_annual: float = 0.0) -> pd.Series:
    """Retorno neto de cada operación (simple, sin componer con el resto)."""
    if trades.empty:
        return pd.Series(dtype=float)
    raw = trades["side"] * (trades["exit_px"] / trades["entry_px"] - 1)
    nights = (trades["exit_date"] - trades["entry_date"]).dt.days
    r = raw - 2 * cost_bps / 1e4 - financing_annual * nights / 365.0
    r.index = trades["exit_date"]
    return r


def trade_stats(trades: pd.DataFrame, cost_bps: float = 0.0, financing_annual: float = 0.0) -> dict:
    """Lo que anuncian los vendedores de estrategias, más la concentración del beneficio."""
    r = trade_returns(trades, cost_bps, financing_annual)
    if r.empty:
        return {"n_trades": 0}
    wins, losses = r[r > 0], r[r <= 0]
    total = r.sum()
    top5 = r.sort_values(ascending=False).head(5).sum()
    hold = (trades["exit_date"] - trades["entry_date"]).dt.days
    return {
        "n_trades": int(len(r)),
        "win_rate": float(len(wins) / len(r)),
        "profit_factor": float(wins.sum() / -losses.sum()) if losses.sum() < 0 else float("inf"),
        "avg_trade": float(r.mean()),
        "median_trade": float(r.median()),
        "avg_win": float(wins.mean()) if len(wins) else float("nan"),
        "avg_loss": float(losses.mean()) if len(losses) else float("nan"),
        "avg_hold_calendar_days": float(hold.mean()),
        "top5_share_of_profit": float(top5 / total) if total > 0 else float("nan"),
    }


def yearly_returns(returns: pd.Series) -> pd.Series:
    r = returns.dropna()
    return (1 + r).groupby(r.index.year).prod() - 1


def year_stats(returns: pd.Series) -> dict:
    y = yearly_returns(returns)
    logs = np.log1p(y)
    tot = logs.sum()
    return {
        "years": int(len(y)),
        "profitable_years": int((y > 0).sum()),
        "best_year": int(y.idxmax()) if len(y) else None,
        "best_year_share_of_log_return": float(logs.max() / tot) if tot > 0 else float("nan"),
        "by_year": {int(k): float(v) for k, v in y.items()},
    }


def exposure_matched(bh_returns: pd.Series, exposure: float, rf_daily: pd.Series | None = None) -> pd.Series:
    """B&H con peso constante = exposición de la estrategia y el resto en rf (rebalanceo diario).

    Tiene el mismo Sharpe que B&H (exceso escalado), pero su CAGR y su MaxDD son comparables con una
    estrategia que solo está invertida una fracción del tiempo.
    """
    rf = 0.0 if rf_daily is None else rf_daily.reindex(bh_returns.index).fillna(0.0)
    return exposure * bh_returns + (1 - exposure) * rf
