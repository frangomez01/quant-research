"""[028] Descarga los 13F de los 25 fondos y mapea CUSIP → ticker. Ejecutar en el PC (la nube no llega a sec.gov).

Uso:  set SEC_USER_AGENT=quant-research research@example.com
      python scripts/download_13f.py [--data-dir RUTA]
Salida (en <data-dir>/raw/13f/): XML por 13F, filings.csv, download_log.csv, cusip_map.csv, holdings.parquet
"""
import argparse
from pathlib import Path

from qr.positioning import f13

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", type=Path, default=None)
    ap.add_argument("--openfigi-key", default=None)
    a = ap.parse_args()
    raw = (a.data_dir / "raw" / "13f") if a.data_dir else f13.RAW
    filings = f13.download_all(raw)
    print(f"13F descargados: {len(filings)}")
    print(filings.groupby("fondo").size().to_string())
    h = f13.load_holdings(raw)
    m = f13.map_cusips(sorted(h["cusip"].unique()), raw, a.openfigi_key)
    h = h.merge(m[["cusip", "ticker", "sec_type"]], on="cusip", how="left")
    h.to_parquet(raw / "holdings.parquet", index=False)
    print(f"posiciones: {len(h)}, CUSIP: {h['cusip'].nunique()}, con ticker: {h['ticker'].notna().mean():.1%}")
    pub, acts = f13.export_public(h, raw)
    w = h.assign(ok=f13.ticker_ok(h).notna(), y=h["filing_date"].dt.year)
    cov = w.groupby(["y", "fondo", "filing_date"]).apply(lambda g: g.loc[g["ok"], "value"].sum() / g["value"].sum())
    print(f"utilizables: {w['ok'].mean():.1%} de posiciones; cobertura por peso por año:")
    print(cov.groupby(level=0).mean().round(3).to_string())
    print(f"holdings_tickers: {len(pub)} filas; acciones: {acts['accion'].value_counts().to_dict()}")
