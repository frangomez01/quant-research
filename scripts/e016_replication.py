"""[016] Replicación del reel: momentum 12 m (016d) e IBS (016a).

Uso:  python scripts/download_replication.py   # una vez (Yahoo)
      python scripts/e016_replication.py
Salida: reports/e016_replication.json, reports/e016_*_grid.csv, reports/figures/e016_*.png, reports/replicacion_reel.md
"""
from __future__ import annotations

import sys

from qr.studies.e016_replication import run

if __name__ == "__main__":
    sys.exit(run())
