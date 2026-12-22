"""[036] Cartera de primas de riesgo (pre-registro en RESEARCH_LOG [036]).

Uso:  python scripts/e036_risk_premia.py --download   (Yahoo -> data/e036; solo la primera vez)
      python scripts/e036_risk_premia.py
Requiere además PUT.csv de Cboe en data/e036/raw/cboe/ (scripts/e007_options_proxy.py --download lo baja a data/raw/cboe/).
"""
import sys

from qr.studies.e036_risk_premia import download, run

if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    sys.exit(run())
