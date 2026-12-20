"""[015] SMA200 y vol targeting en EE. UU. 1926-1993. Necesita data/raw/french/F-F_Research_Data_Factors_daily_CSV.zip"""
import sys

from qr.studies.e015_us_market_1926 import run

if __name__ == "__main__":
    sys.exit(run())
