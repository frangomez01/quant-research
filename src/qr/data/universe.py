"""Universo inicial y constantes de partición de datos."""
from __future__ import annotations

import pandas as pd

# ticker -> clase de activo (se usa para umbrales de calidad y para costes)
UNIVERSE: dict[str, str] = {
    "SPY": "equity_us",      # S&P 500
    "QQQ": "equity_us",      # Nasdaq 100
    "IWM": "equity_us",      # Russell 2000
    "EFA": "equity_intl",    # desarrollados ex-US
    "EEM": "equity_em",      # emergentes
    "TLT": "bond",           # Treasuries 20+ años
    "IEF": "bond",           # Treasuries 7-10 años
    "GLD": "commodity",      # oro
    "DBC": "commodity",      # cesta de materias primas
    "VNQ": "real_estate",    # REITs
    "BTC-USD": "crypto",
}

# Los 9 SPDR sectoriales originales (1998-12). XLRE y XLC nacieron después y se dejan fuera
# para no depender de qué sectores existen hoy.
SECTORS: dict[str, str] = {t: "equity_us" for t in
                           ("XLB", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY")}

# Solo para el estudio de COT. Fuera de UNIVERSE para no cambiar el universo "etfs" de estudios anteriores.
EXTRA: dict[str, str] = {"USO": "commodity"}

# Todo lo que sea >= HOLDOUT_START queda sellado hasta la validación final previa a paper trading (ver ROADMAP).
HOLDOUT_START = pd.Timestamp("2024-01-01")

# Retorno diario absoluto a partir del cual se marca como sospechoso.
EXTREME_RETURN: dict[str, float] = {
    "equity_us": 0.15,
    "equity_intl": 0.15,
    "equity_em": 0.20,
    "bond": 0.08,
    "commodity": 0.15,
    "real_estate": 0.20,
    "crypto": 0.40,
}

TRADING_DAYS = {"crypto": 365}
DEFAULT_TRADING_DAYS = 252


def asset_class(ticker: str) -> str:
    return {**EXTRA, **UNIVERSE}.get(ticker, "equity_us")
