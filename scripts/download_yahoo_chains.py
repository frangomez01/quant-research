"""Foto de las cadenas de opciones de Yahoo (bid/ask) para [025]. Uso: python scripts/download_yahoo_chains.py SPY QQQ"""
import sys

from qr.options.chains import fetch_yahoo, save_yahoo

if __name__ == "__main__":
    for sym in sys.argv[1:] or ["SPY", "QQQ"]:
        df, meta = fetch_yahoo(sym)
        print(save_yahoo(df, meta), len(df), meta)
