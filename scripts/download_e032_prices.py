"""[032] Precios diarios de Yahoo (OHLC + Adj Close + splits) de los emisores con compras de insiders.

Uso: python scripts/download_e032_prices.py [--dir data/raw/form4]
Corta en 2023-12-31 al guardar: el holdout 2024+ no se descarga a disco.
"""
import argparse
import json
import time
from pathlib import Path

import pandas as pd
import yfinance as yf

END = "2024-01-01"


def _limited() -> bool:
    """Un lote vacío puede ser de deslistados; solo es límite si Yahoo tampoco da AAPL/SPY."""
    probe = yf.download(["AAPL", "SPY"], period="5d", progress=False, threads=False)
    return probe.empty

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", type=Path, default=Path("data/raw/form4"))
    ap.add_argument("--batch", type=int, default=50)
    ap.add_argument("--tries", type=int, default=3)
    ap.add_argument("--sleep", type=float, default=4.0)
    ap.add_argument("--wait", type=float, default=900.0)
    a = ap.parse_args()
    ev = pd.read_parquet(a.dir / "events_all.parquet")
    ev = ev[(ev["filing_date"] >= "2011-06-01") & (ev["filing_date"] < END)]
    tickers = sorted(set(ev["ticker"]) | {"IWM", "SPY"})
    out = a.dir / "prices"
    out.mkdir(exist_ok=True)
    # reanudable: descarga solo lo que falta; Yahoo limita (429) y entonces devuelve vacío,
    # así que un ticker solo se da por inexistente tras --tries intentos vacíos
    tries_f = out / "empty_tries.json"
    tries = json.loads(tries_f.read_text()) if tries_f.exists() else {}
    have = set()
    for f in out.glob("b*.parquet"):
        have |= set(pd.read_parquet(f, columns=["ticker"])["ticker"].unique())
    todo = [t for t in tickers if t not in have and tries.get(t, 0) < a.tries]
    print(f"tickers: {len(tickers)}, con datos: {len(have)}, pendientes: {len(todo)}", flush=True)
    k0 = len(list(out.glob("b*.parquet")))
    for k in range(0, len(todo), a.batch):
        tk = todo[k:k + a.batch]
        df = yf.download(tk, start="2011-01-01", end=END, auto_adjust=False, actions=True,
                         group_by="ticker", progress=False, threads=True)
        long = df.stack(level=0, future_stack=True).rename_axis(["date", "ticker"]).reset_index()
        long = long.dropna(subset=["Close"])
        got = set(long["ticker"].unique())
        if not got and len(tk) >= 20 and _limited():  # vacío + la sonda también falla = límite de Yahoo
            print("límite de Yahoo: espero", flush=True)
            time.sleep(a.wait)
            continue
        if got:
            long.to_parquet(out / f"b{k0:05d}.parquet", index=False)
            k0 += 1
        for t in tk:
            if t not in got:
                tries[t] = tries.get(t, 0) + 1
        tries_f.write_text(json.dumps(tries))
        print(k, len(todo), len(got), flush=True)
        time.sleep(a.sleep)
    # un solo fichero compacto para llevarlo a otra máquina
    allp = pd.concat([pd.read_parquet(f) for f in sorted(out.glob("b*.parquet"))], ignore_index=True)
    allp.to_parquet(a.dir / "e032_prices_all.parquet", index=False)
    print(f"total: {allp['ticker'].nunique()} tickers con datos, {len(allp)} filas -> e032_prices_all.parquet")
