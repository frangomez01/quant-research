"""Costes de transacción por clase de activo, en bps de nocional por lado (one-way).

Incluye comisión + medio spread + slippage. Supuestos para un particular con broker
barato (IBKR) y órdenes a mercado/cierre en ETFs muy líquidos; deliberadamente algo
conservadores. Cripto: comisión taker de exchange grande + spread.
"""
from __future__ import annotations

import pandas as pd

from qr.data.universe import asset_class

COST_BPS: dict[str, float] = {
    "equity_us": 3.0,
    "equity_intl": 5.0,
    "equity_em": 7.0,
    "bond": 3.0,
    "commodity": 6.0,
    "real_estate": 5.0,
    "crypto": 25.0,
}


def cost_vector(tickers, multiplier: float = 1.0, overrides: dict[str, float] | None = None) -> pd.Series:
    """bps por ticker. `multiplier` sirve para tests de sensibilidad (x2, x3...)."""
    overrides = overrides or {}
    return pd.Series({t: overrides.get(t, COST_BPS[asset_class(t)]) * multiplier for t in tickers})
