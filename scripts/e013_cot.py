"""[013] COT y selector de régimen. Uso: python scripts/download_cot.py && python scripts/e013_cot.py"""
import sys

from qr.studies.e013_cot import run

if __name__ == "__main__":
    sys.exit(run())
