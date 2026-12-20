"""[009]-[012] Tanda de ETFs pre-registrada. Uso: python scripts/e009_etf_batch.py"""
import sys

from qr.studies.e009_etf_batch import figure, run

if __name__ == "__main__":
    code = run()
    print(figure())
    sys.exit(code)
