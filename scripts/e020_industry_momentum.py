"""[020] Uso: python scripts/e020_industry_momentum.py (necesita data/raw/french/12_Industry_Portfolios.csv)"""
import sys

from qr.studies.e020_industry_momentum import run

if __name__ == "__main__":
    sys.exit(run())
