"""[001] Datos + buy & hold (roadmap v1, fase 1) (lógica testeable; el script solo la llama)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Callable

import pandas as pd

from qr.backtest.benchmarks import buy_and_hold_table
from qr.data import UNIVERSE, build_store, load_prices
from qr.data import build_rf_store
from qr.data.sources import fetch_riskfree, fetch_yahoo
from qr.data.store import DATA_DIR, ROOT

REPORTS_DIR = ROOT / "reports"


def run(fetch: Callable[[list[str]], pd.DataFrame] | None = None,
        data_dir: Path = DATA_DIR, reports_dir: Path = REPORTS_DIR,
        universe: dict[str, str] = UNIVERSE,
        fetch_rf: Callable[[], pd.Series] | None = None, **store_kw) -> int:
    fetch = fetch or (lambda t: fetch_yahoo(t, start="1990-01-01"))
    print(f"[1/3] Descargando {len(universe)} tickers...")
    raw = fetch(list(universe))
    print(f"      {len(raw)} filas, {raw['ticker'].nunique()} tickers")

    print(f"[2/3] Validando y guardando en {data_dir}")
    manifest = build_store(raw, data_dir, **store_kw)
    manifest.update(build_rf_store((fetch_rf or fetch_riskfree)(), data_dir, **store_kw))
    print(json.dumps(manifest, indent=2))

    print("[3/3] Buy & hold")
    kw = {"data_dir": data_dir, **({"holdout_start": store_kw["holdout_start"]} if "holdout_start" in store_kw else {})}
    etfs = [t for t, c in universe.items() if c != "crypto"]
    crypto = [t for t, c in universe.items() if c == "crypto"]
    tables = []
    if etfs:  # periodo común, limitado por el ETF más joven
        tables.append(buy_and_hold_table(load_prices(etfs, **kw)))
    for t in crypto:  # cripto aparte, 365 días/año
        tables.append(buy_and_hold_table(load_prices([t], align="union", **kw), periods=365))
    table = pd.concat(tables)
    reports_dir.mkdir(parents=True, exist_ok=True)
    out = reports_dir / "e001_buy_and_hold.csv"
    table.to_csv(out)
    with pd.option_context("display.float_format", "{:.3f}".format, "display.width", 140):
        print(table[["start", "end", "years", "cagr", "vol", "sharpe", "max_dd"]].to_string())
    print(f"OK -> {out}")
    return 0
