"""[037] Descarga SPY, QQQ y ^IRX. Por defecto SOLO el periodo de ajuste (hasta 2015-12-31).

Uso: python scripts/download_e037.py            # ajuste
     python scripts/download_e037.py --validacion   # solo tras la aprobación de fran
"""
import json
import sys

from qr.studies.e037_ibs_trend_voltarget import download

if __name__ == "__main__":
    print(json.dumps(download(validation="--validacion" in sys.argv), indent=2))
