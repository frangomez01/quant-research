"""[008] Construye el almacén de precios con IBKR desde 2010 y Yahoo antes (ver qr.data.splice).

Uso:  python scripts/download_ibkr.py [--refresh] [--port 4002]     # IB Gateway paper abierto
Salida: data/raw/ibkr/daily/*.parquet, data/{raw,processed,holdout}/prices.parquet, rf.parquet,
        data/processed/manifest.json, reports/e008_data_check.csv
"""
from __future__ import annotations

import argparse
import json
import sys

import pandas as pd

from qr.broker.history import fetch_ibkr
from qr.broker.paper import PaperIB
from qr.data import UNIVERSE, build_rf_store, build_store
from qr.data.sources import fetch_riskfree, fetch_yahoo
from qr.data.splice import splice
from qr.data.store import ROOT
from qr.data.universe import EXTRA, HOLDOUT_START, SECTORS


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=4002)
    ap.add_argument("--refresh", action="store_true")
    a = ap.parse_args()
    names = [t for t, c in {**UNIVERSE, **SECTORS, **EXTRA}.items() if c != "crypto"]
    crypto = [t for t, c in UNIVERSE.items() if c == "crypto"]

    ib = PaperIB().connect(port=a.port)
    try:
        ibkr = fetch_ibkr(ib, names, refresh=a.refresh)
    finally:
        ib.disconnect()
    yahoo = fetch_yahoo(names + crypto)
    # el control se hace solo antes del holdout para no mirar su contenido
    pre = [d[d["date"] < HOLDOUT_START] for d in (yahoo, ibkr)]
    _, checks = splice(*pre)
    prices, _ = splice(yahoo, ibkr)
    prices = pd.concat([prices, yahoo[yahoo["ticker"].isin(crypto)]], ignore_index=True)
    manifest = build_store(prices) | build_rf_store(fetch_riskfree())
    checks.to_csv(ROOT / "reports" / "e008_data_check.csv")
    print(checks.to_string())
    print(json.dumps(manifest, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
