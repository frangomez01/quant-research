"""Fase 1: descarga el universo, valida, sella el holdout y calcula buy & hold.

Uso:  python scripts/download_data.py
Salida: data/{raw,processed,holdout}/prices.parquet, data/processed/manifest.json,
        data/processed/quality_report.csv, reports/phase1_buy_and_hold.csv
"""
from __future__ import annotations

import json

from qr.backtest.benchmarks import buy_and_hold_table
from qr.data import UNIVERSE, build_store, load_prices
from qr.data.sources import fetch_yahoo
from qr.data.store import ROOT


def main() -> None:
    raw = fetch_yahoo(list(UNIVERSE), start="1990-01-01")
    manifest = build_store(raw)
    print(json.dumps(manifest, indent=2))

    etfs = [t for t, c in UNIVERSE.items() if c != "crypto"]
    out = ROOT / "reports"
    # ETFs: periodo común (limitado por el ETF más joven); BTC aparte (365 días/año)
    t_etf = buy_and_hold_table(load_prices(etfs))
    t_btc = buy_and_hold_table(load_prices(["BTC-USD"], align="union"), periods=365)
    table = t_etf._append(t_btc)
    table.to_csv(out / "phase1_buy_and_hold.csv")
    print(table[["start", "end", "cagr", "vol", "sharpe", "max_dd"]].to_string())


if __name__ == "__main__":
    main()
