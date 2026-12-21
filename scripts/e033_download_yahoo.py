"""[033] Fase 0: NQ=F y ES=F de Yahoo en 1 min (30 días, solo desarrollo) y en diario (SMA20)."""
from __future__ import annotations

from qr.data.sources import fetch_yahoo
from qr.data.yahoo_intraday import YAHOO_1M, update_1m

if __name__ == "__main__":
    for tk in ("NQ=F", "ES=F"):
        df = update_1m(tk)
        print(f"{tk}: {len(df)} velas, {df.index[0]} -> {df.index[-1]}")
    d = fetch_yahoo(["NQ=F", "ES=F"], start="2000-01-01")
    d.to_parquet(YAHOO_1M.parent / "nq_es_daily.parquet", index=False)
    print(d.groupby("ticker")["date"].agg(["min", "max", "count"]))
