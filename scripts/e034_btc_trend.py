"""[034] Tendencia en BTC desde 2014. Descarga Coin Metrics si falta (o con --download)."""
import json
import sys

import matplotlib

matplotlib.use("Agg")

from qr.data.coinmetrics import PATH, download_btc
from qr.studies.e034_btc_trend import run
from qr.validation.report import to_jsonable

if __name__ == "__main__":
    if "--download" in sys.argv or not PATH.exists():
        s = download_btc()
        print(f"Coin Metrics: {s.index[0].date()} → {s.index[-1].date()} ({len(s)} días)")
    print(json.dumps(to_jsonable(run()), indent=1, ensure_ascii=False, default=str))
