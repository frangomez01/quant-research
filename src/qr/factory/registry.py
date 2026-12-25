"""Registro de estrategias para la fábrica.

Cada entrada: fn(ctx, **params) -> estrategia (prices -> targets).
`ctx` da acceso a datos extra (OHLC, calendarios) sin romper la interfaz pura.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

import pandas as pd

from qr.strategies.baselines import sma_cross, tsmom, vol_target
from qr.strategies.portfolio import defensive_portfolio
from qr.strategies.published import dual_momentum, rsi_bollinger, turn_of_month, xs_momentum


@dataclass
class Context:
    ohlc: dict[str, pd.DataFrame] | None = None
    extra: dict = field(default_factory=dict)

    def until(self, date) -> "Context":
        """Los mismos datos, cortados en `date`: lo que se habría visto ese día."""
        cut = lambda x: x.loc[:date] if isinstance(x, (pd.Series, pd.DataFrame)) else x
        return Context(ohlc=None if self.ohlc is None else {t: cut(d) for t, d in self.ohlc.items()},
                       extra={k: cut(v) for k, v in self.extra.items()})


STRATEGIES: dict[str, Callable] = {}


def register(name: str):
    def deco(fn):
        if name in STRATEGIES:
            raise KeyError(f"estrategia duplicada: {name}")
        STRATEGIES[name] = fn
        return fn
    return deco


@register("vol_target")
def _vt(ctx, **p):
    return vol_target(**p)


@register("tsmom")
def _ts(ctx, **p):
    return tsmom(**p)


@register("sma_cross")
def _sma(ctx, use_adx: bool = False, **p):
    return sma_cross(adx_ohlc=ctx.ohlc if use_adx else None, **p)


@register("defensive_portfolio")
def _dp(ctx, **p):
    return defensive_portfolio(**p)


@register("turn_of_month")
def _tom(ctx, **p):
    return turn_of_month(**p)


@register("dual_momentum")
def _dm(ctx, **p):
    return dual_momentum(ctx.extra["rf_annual"], **p)


@register("xs_momentum")
def _xs(ctx, formation: str | None = None, **p):
    """formation: "6-0" o "12-1" (meses de formación - meses omitidos)."""
    if formation:
        months, skip = (int(x) for x in formation.split("-"))
        p = {**p, "lookback": 21 * months, "skip": 21 * skip}
    return xs_momentum(**p)


@register("rsi_bollinger")
def _rb(ctx, **p):
    return rsi_bollinger(**p)


def build(name: str, ctx: Context, params: dict):
    if name not in STRATEGIES:
        raise KeyError(f"estrategia no registrada: {name}. Disponibles: {sorted(STRATEGIES)}")
    return STRATEGIES[name](ctx, **params)
