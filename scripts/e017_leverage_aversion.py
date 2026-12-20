"""[017] Uso: python scripts/e017_leverage_aversion.py [--download] [--sin-vix]"""
import sys

from qr.studies.e017_leverage_aversion import download, run

if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    sys.exit(run(include_vix="--sin-vix" not in sys.argv))
