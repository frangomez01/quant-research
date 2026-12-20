"""Replicación de estrategias publicadas (RESEARCH_LOG [019], plantilla en replication/TEMPLATE.md).

Las estrategias se expresan como una lista de operaciones (entrada y salida con fecha y precio).
`trades` convierte esa lista en retornos diarios y en las métricas que suelen anunciarse
(win rate, profit factor, años rentables); `report` añade las que no se anuncian
(Sharpe, drawdown, exposición, B&H escalado a la exposición, concentración, DSR).
"""
from .trades import (TRADE_COLUMNS, exposure_matched, trade_returns, trade_stats, trades_to_daily,
                     yearly_returns)

__all__ = ["TRADE_COLUMNS", "exposure_matched", "trade_returns", "trade_stats", "trades_to_daily",
           "yearly_returns"]
