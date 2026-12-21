"""[035] IBS en QQQ con ejecución MOC, etapa 1 (hasta 2023-12). --download baja QQQ diario y ^IRX de Yahoo."""
import json
import sys

import matplotlib

matplotlib.use("Agg")

from qr.studies.e035_ibs_moc import YAHOO, download_yahoo, run
from qr.validation.report import to_jsonable

if __name__ == "__main__":
    if "--download" in sys.argv or not (YAHOO / "qqq.parquet").exists():
        download_yahoo()
    out = run()
    out.pop("report")
    print(json.dumps(to_jsonable(out), indent=1, ensure_ascii=False, default=str))
