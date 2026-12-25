"""[038] Fase 2: recalcula IV y griegas de SPY y mide errores. Descarga ^VIX solo para contrastar.

--rebuild vuelve a calcular las IV aunque ya existan.
"""
import sys

import yfinance as yf

from qr.studies.e038_pricing import run

if __name__ == "__main__":
    h = yf.Ticker("^VIX").history(start="2008-01-01", end="2025-12-13")["Close"]
    h.index = h.index.tz_localize(None).normalize()
    for k, v in run(h, rebuild="--rebuild" in sys.argv).items():
        print(f"\n== {k}\n{v.to_string() if hasattr(v, 'to_string') else v}")
