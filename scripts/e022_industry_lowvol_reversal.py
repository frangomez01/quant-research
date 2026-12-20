"""[022]-[023] Uso: python scripts/e022_industry_lowvol_reversal.py (necesita data/raw/french/12_Industry_Portfolios.csv)"""
import sys

from qr.studies.e022_industry_lowvol_reversal import run

if __name__ == "__main__":
    sys.exit(run())
