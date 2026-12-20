"""[001] Datos + buy & hold (roadmap v1, fase 1): descarga el universo, valida, sella el holdout y calcula buy & hold.

Uso:  python scripts/download_data.py
Salida: data/{raw,processed,holdout}/prices.parquet, data/processed/manifest.json,
        data/processed/quality_report.csv, reports/e001_buy_and_hold.csv
"""
from __future__ import annotations

import sys

from qr.studies.e001_buy_and_hold import run

if __name__ == "__main__":
    sys.exit(run())
