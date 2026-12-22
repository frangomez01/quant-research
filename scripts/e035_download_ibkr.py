"""[035] Descarga QQQ en barras de 5 min (RTH) desde IB Gateway paper. Solo lectura, clientId 35.

Uso:  python scripts/e035_download_ibkr.py --probe    # solo diciembre de 2023
      python scripts/e035_download_ibkr.py            # 2000 → 2023; reanudable
      python scripts/e035_download_ibkr.py --holdout  # 2024 → 2026-11: SOLO si la etapa 1 de [035] pasa
Salida: data/raw/ibkr/5m/QQQ/AAAAMM.parquet, el consolidado data/raw/ibkr/5m/QQQ_5m.parquet y download_QQQ.log
"""
from __future__ import annotations

import argparse
import sys
import time

import pandas as pd
from ib_async import Stock

from qr.broker.history import Pacer
from qr.broker.paper import PaperIB
from qr.broker.rth_bars import DIR_5M, DownloadError, download, load


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=4002)
    ap.add_argument("--probe", action="store_true")
    ap.add_argument("--holdout", action="store_true")
    ap.add_argument("--attempts", type=int, default=20)
    a = ap.parse_args()
    start, end = ("2024-01-01", "2026-12-01") if a.holdout else ("2000-01-01", "2024-01-01")
    if a.probe:
        start, end = "2023-12-01", "2024-01-01"
    DIR_5M.mkdir(parents=True, exist_ok=True)
    with open(DIR_5M / "download_QQQ.log", "a", encoding="utf-8") as f:
        def log(msg: str) -> None:
            line = f"{pd.Timestamp.now():%Y-%m-%d %H:%M:%S} {msg}"
            print(line, flush=True)
            f.write(line + "\n")
            f.flush()

        for _ in range(1 if a.probe else a.attempts):
            ib = PaperIB()
            try:
                ib.connect(port=a.port, clientId=35, timeout=20)
                (c,) = ib.qualifyContracts(Stock("QQQ", "SMART", "USD", primaryExchange="NASDAQ"))
                # ritmo suave: otra descarga puede estar usando el mismo Gateway
                n = download(ib, c, "QQQ", start, end, Pacer(n=30, window=600, gap=5, sleep=ib.sleep),
                             allow_holdout=a.holdout, log=log)
                out = DIR_5M / ("QQQ_5m_holdout.parquet" if a.holdout else "QQQ_5m.parquet")
                df = load("QQQ")
                lo, hi = pd.Timestamp(start, tz="UTC"), pd.Timestamp(end, tz="UTC")
                df[(df.index >= lo) & (df.index < hi)].to_parquet(out)
                log(f"FIN: {n} barras, {df.index[0]} -> {df.index[-1]}, {out}")
                return 0
            except (OSError, TimeoutError, DownloadError) as e:
                log(f"{type(e).__name__}: {e}")
                if not a.probe:
                    time.sleep(300)
            finally:
                ib.disconnect()
    return 1


if __name__ == "__main__":
    sys.exit(main())
