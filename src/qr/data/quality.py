"""Checks de calidad sobre datos en formato largo (date, ticker, OHLC, adj_close, volume)."""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from .universe import EXTREME_RETURN, asset_class


@dataclass
class Issue:
    ticker: str
    check: str
    date: pd.Timestamp | None
    detail: str
    severity: str = "warning"  # "error" bloquea el pipeline


def check_prices(df: pd.DataFrame, max_gap_days: int = 7) -> list[Issue]:
    issues: list[Issue] = []
    for tk, g in df.groupby("ticker", sort=True):
        g = g.sort_values("date")
        cls = asset_class(tk)

        dup = g["date"].duplicated()
        for d in g.loc[dup, "date"]:
            issues.append(Issue(tk, "duplicate_date", d, "fecha repetida", "error"))

        for col in ["open", "high", "low", "close", "adj_close"]:
            bad = g[col] <= 0
            for d in g.loc[bad, "date"]:
                issues.append(Issue(tk, "non_positive", d, f"{col} <= 0", "error"))

        nan = g[["close", "adj_close"]].isna().any(axis=1)
        for d in g.loc[nan, "date"]:
            issues.append(Issue(tk, "missing", d, "close/adj_close NaN", "error"))

        ohlc_bad = (g["high"] < g[["open", "close"]].max(axis=1) - 1e-9) | (
            g["low"] > g[["open", "close"]].min(axis=1) + 1e-9)
        for d in g.loc[ohlc_bad, "date"]:
            issues.append(Issue(tk, "ohlc_inconsistent", d, "high/low no envuelven open/close"))

        gaps = g["date"].diff().dt.days
        for d, n in zip(g.loc[gaps > max_gap_days, "date"], gaps[gaps > max_gap_days]):
            issues.append(Issue(tk, "gap", d, f"{int(n)} días naturales sin datos"))

        r = g["adj_close"].pct_change()
        thr = EXTREME_RETURN.get(cls, 0.2)
        for d, x in zip(g.loc[r.abs() > thr, "date"], r[r.abs() > thr]):
            issues.append(Issue(tk, "extreme_return", d, f"retorno {x:+.1%} (umbral {thr:.0%})"))
    return issues


def issues_frame(issues: list[Issue]) -> pd.DataFrame:
    return pd.DataFrame([i.__dict__ for i in issues],
                        columns=["ticker", "check", "date", "detail", "severity"])


def assert_clean(issues: list[Issue]) -> None:
    errors = [i for i in issues if i.severity == "error"]
    if errors:
        raise ValueError(f"{len(errors)} errores de calidad, p.ej. {errors[0]}")
