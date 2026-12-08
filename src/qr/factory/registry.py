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


@dataclass
class Context:
    ohlc: dict[str, pd.DataFrame] | None = None
    extra: dict = field(default_factory=dict)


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


def build(name: str, ctx: Context, params: dict):
    if name not in STRATEGIES:
        raise KeyError(f"estrategia no registrada: {name}. Disponibles: {sorted(STRATEGIES)}")
    return STRATEGIES[name](ctx, **params)
