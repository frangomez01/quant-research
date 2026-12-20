"""[016] Descarga reproducible de OHLC diario (Yahoo) y T-bill para la replicación.

Uso:  python scripts/download_replication.py
Salida: data/raw/replication/{daily,rf}.parquet y manifest.json (historia completa; los
estudios cortan en el holdout salvo que se pida lo contrario).
"""
from __future__ import annotations

import json
import sys

from qr.replication.data import download

if __name__ == "__main__":
    print(json.dumps(download(), indent=2))
    sys.exit(0)
