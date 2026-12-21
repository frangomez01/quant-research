"""[019c] Velas horarias bid/ask de Dukascopy, 2003-2023 (nada del holdout).

Uso:  python scripts/download_dukascopy.py [--pairs USDJPY,EURUSD,GBPUSD] [--gap 30]
Salida: data/raw/ibkr/intraday/<PAR>_{BID,ASK}_1h/*.parquet y dukascopy.log. Reanudable.
"""
from __future__ import annotations

import argparse
import sys

import pandas as pd

from qr.broker.intraday import INTRADAY_DIR
from qr.data.dukascopy import download


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pairs", default="USDJPY,EURUSD,GBPUSD")
    ap.add_argument("--start", default="2003-05-01")
    ap.add_argument("--gap", type=float, default=30.0)
    ap.add_argument("--sides", default="BID,ASK")
    a = ap.parse_args()
    INTRADAY_DIR.mkdir(parents=True, exist_ok=True)
    logf = open(INTRADAY_DIR / "dukascopy.log", "a", encoding="utf-8")

    def log(msg):
        line = f"{pd.Timestamp.now():%Y-%m-%d %H:%M:%S} {msg}"
        print(line, flush=True)
        logf.write(line + "\n"); logf.flush()

    for pair in a.pairs.split(","):
        for side in a.sides.split(","):
            download(pair, side, a.start, "2023-12-01", INTRADAY_DIR, gap=a.gap, log=log)
    return 0


if __name__ == "__main__":
    sys.exit(main())
