"""Descarga de Yahoo para [043]: precio con splits y precio ajustado de todos los miembros históricos.

Los miembros salen del wheel index-constitution 2.1.0 (PyPI, MIT), history/sp500.csv -> data/raw/e043/members.csv.
Uso: python scripts/download_e043.py
"""
from pathlib import Path
import time

import pandas as pd
import yfinance as yf

RAW = Path("data/raw/e043")
START, END = "1996-12-01", "2026-12-26"   # END exclusivo: última sesión 2026-12-24


def main() -> None:
    mem = pd.read_csv(RAW / "members.csv", parse_dates=["opt_in", "opt_out"])
    mem = mem[mem["opt_out"].isna() | (mem["opt_out"] > "1997-12-31")]
    syms = sorted({s.replace(".", "-") for s in mem["symbol"]} | {"SPY", "^IRX", "EURUSD=X"})
    close, adj = [], []
    for i in range(0, len(syms), 60):
        d = yf.download(syms[i:i + 60], start=START, end=END, auto_adjust=False, progress=False)
        close.append(d["Close"])
        adj.append(d["Adj Close"])
        time.sleep(1)
    for name, parts in (("close", close), ("adj", adj)):
        df = pd.concat(parts, axis=1).dropna(axis=1, how="all")
        df.index = pd.to_datetime(df.index).tz_localize(None)
        df.to_parquet(RAW / f"{name}.parquet")
        print(name, df.shape, df.index[-1].date())


if __name__ == "__main__":
    main()
