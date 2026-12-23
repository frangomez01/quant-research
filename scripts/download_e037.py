"""[037] Descarga SPY, QQQ y ^IRX cortados en el último día de cada periodo (por defecto, el ajuste: 2015).

Uso: python scripts/download_e037.py [ajuste | validacion_2016_2023 | validacion_completa]
`validacion_completa` incluye 2024+: solo para las candidatas que sobrevivan a 2016-2023.
"""
import json
import sys

from qr.studies.e037_ibs_trend_voltarget import download

if __name__ == "__main__":
    print(json.dumps(download(sys.argv[1] if len(sys.argv) > 1 else "ajuste"), indent=2))
