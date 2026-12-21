"""[031] Deriva nocturna. Uso: python scripts/e031_overnight.py (tras scripts/download_replication.py)."""
import sys

from qr.studies.e031_overnight import run

if __name__ == "__main__":
    sys.exit(run())
