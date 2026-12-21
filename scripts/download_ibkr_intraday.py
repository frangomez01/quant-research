"""[019c]/[030] Barras intradía de IBKR (IB Gateway paper abierto, solo lectura).

Uso:  python scripts/download_ibkr_intraday.py [--port 4002] [--only usdjpy,spy]
Orden: USD/JPY bid y ask horarios, SPY 30 min, EUR/USD y GBP/USD. Reanudable: relanzar continúa.
Salida: data/raw/ibkr/intraday/<nombre>/*.parquet y data/raw/ibkr/intraday/download.log
"""
from __future__ import annotations

import argparse
import sys

import pandas as pd
from ib_async import Forex, Stock

from qr.broker.intraday import INTRADAY_DIR, DataPermissionError, fetch_chunks
from qr.broker.paper import PaperIB

JOBS = [
    ("usdjpy", "USDJPY_BID_1h", lambda: Forex("USDJPY"), "BID", "1 hour", False),
    ("usdjpy", "USDJPY_ASK_1h", lambda: Forex("USDJPY"), "ASK", "1 hour", False),
    ("spy", "SPY_TRADES_30m", lambda: Stock("SPY", "SMART", "USD"), "TRADES", "30 mins", True),
    ("eurusd", "EURUSD_BID_1h", lambda: Forex("EURUSD"), "BID", "1 hour", False),
    ("eurusd", "EURUSD_ASK_1h", lambda: Forex("EURUSD"), "ASK", "1 hour", False),
    ("gbpusd", "GBPUSD_BID_1h", lambda: Forex("GBPUSD"), "BID", "1 hour", False),
    ("gbpusd", "GBPUSD_ASK_1h", lambda: Forex("GBPUSD"), "ASK", "1 hour", False),
]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=4002)
    ap.add_argument("--only", default="")
    ap.add_argument("--start", default="2003-01-01")
    a = ap.parse_args()
    only = {s for s in a.only.split(",") if s}
    INTRADAY_DIR.mkdir(parents=True, exist_ok=True)
    logf = open(INTRADAY_DIR / "download.log", "a", encoding="utf-8")

    def log(msg: str) -> None:
        line = f"{pd.Timestamp.now():%Y-%m-%d %H:%M:%S} {msg}"
        print(line, flush=True)
        logf.write(line + "\n"); logf.flush()

    ib = PaperIB()
    ib.connect(port=a.port)
    end = pd.Timestamp("2024-01-01", tz="UTC")   # nada del holdout
    for key, name, make, what, size, rth in JOBS:
        if only and key not in only:
            continue
        (c,) = ib.qualifyContracts(make())
        log(f"inicio {name}")
        try:
            fetch_chunks(ib, c, name, what, size, pd.Timestamp(a.start), end, use_rth=rth, log=log)
        except DataPermissionError as e:
            log(f"sin permiso de datos, se salta: {e}")
            continue
        log(f"fin {name}")
    ib.disconnect()
    return 0


if __name__ == "__main__":
    sys.exit(main())
