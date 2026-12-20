"""[019] Replicación del reel: momentum 12 m (019d) e IBS (019a).

Uso:  python scripts/download_replication.py   # una vez (Yahoo)
      python scripts/e019_replication.py
Salida: reports/e019_replication.json, reports/e019_*_grid.csv, reports/figures/e019_*.png, reports/replicacion_reel.md
"""
from __future__ import annotations

import sys

from qr.studies.e019_replication import run

if __name__ == "__main__":
    sys.exit(run())
