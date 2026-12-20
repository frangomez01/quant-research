"""[030] Momentum intradía. Uso: python scripts/e030_intraday_momentum.py (tras download_ibkr_intraday.py --only spy)."""
import sys

from qr.studies.e030_intraday_momentum import run

if __name__ == "__main__":
    sys.exit(run())
