"""[028] Momentum 12-1 con y sin filtro 13F. Necesita data/raw/13f/{holdings_tickers,actions}.parquet
(generados en el PC con scripts/download_13f.py). --download baja los precios de Yahoo."""
import json
import sys

import matplotlib

matplotlib.use("Agg")

from qr.studies.e028_13f_momentum import STORE, download_prices, load_holdings, run

if __name__ == "__main__":
    if "--download" in sys.argv or not (STORE / "processed" / "prices.parquet").exists():
        h, _ = load_holdings()
        man = download_prices(sorted(h["ticker"].unique()))
        print(f"tickers con precio: {len(man['tickers'])}; sin datos: {len(man['sin_datos_yahoo'])}")
    print(json.dumps(run(), indent=1, ensure_ascii=False, default=str))
