"""[032] Descarga los Form 4 (SEC, datasets trimestrales) y las acciones en circulación (XBRL frames).

Uso:  SEC_USER_AGENT="nombre contacto@dominio" python scripts/download_form4.py [--out RUTA]
Salida: <out>/tx_YYYYqN.parquet (operaciones P/S), <out>/shares_frames.parquet, <out>/events_all.parquet
"""
import argparse
from pathlib import Path

from qr.positioning import form4

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=Path("data/raw/form4"))
    ap.add_argument("--start", default="2006q1")
    ap.add_argument("--end", default="2025q4")
    a = ap.parse_args()
    tx = form4.download_transactions(a.out, a.start, a.end)
    print(f"operaciones P/S: {len(tx)}; compras P: {(tx['code'] == 'P').sum()}")
    sh = form4.download_shares(a.out)
    print(f"acciones en circulación: {len(sh)} filas, {sh['cik'].nunique()} CIK")
    ev = form4.build_events(tx)
    ev.to_parquet(a.out / "events_all.parquet", index=False)
    print(f"eventos de compra de insiders: {len(ev)}")
