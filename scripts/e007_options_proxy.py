"""[007] Opciones con riesgo definido: backtest proxy con índices Cboe (pre-registro en RESEARCH_LOG [007]).

Uso:  python scripts/e007_options_proxy.py --download   (la primera vez: baja PUT, BXMD, CNDR, CLL y VIX de Cboe)
      python scripts/e007_options_proxy.py              (con los CSV ya en data/raw/cboe/)
Requiere los datos de SPY y rf de scripts/download_data.py.
"""
import sys

from qr.studies.e007_options_proxy import run

if __name__ == "__main__":
    sys.exit(run(download="--download" in sys.argv))
