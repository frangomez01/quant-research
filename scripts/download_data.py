"""Fase 1: descarga el universo, valida, sella el holdout y calcula buy & hold.

Uso:  python scripts/download_data.py
Salida: data/{raw,processed,holdout}/prices.parquet, data/processed/manifest.json,
        data/processed/quality_report.csv, reports/phase1_buy_and_hold.csv
"""
from __future__ import annotations

import sys

from qr.pipeline.phase1 import run

if __name__ == "__main__":
    sys.exit(run())
