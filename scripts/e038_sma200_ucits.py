"""[038] SMA200 2× con ETF europeos. Antes: python scripts/download_e038.py"""
import sys

from qr.studies.e038_sma200_ucits import run

if __name__ == "__main__":
    sys.exit(run())
