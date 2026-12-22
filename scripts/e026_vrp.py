"""[026] VRP del S&P 500. Descarga (si falta) ^VIX, ^GSPC e ^IRX de Yahoo y ejecuta el estudio."""
import json
import sys

import matplotlib

matplotlib.use("Agg")

from qr.studies.e026_vrp import RAW, download, make_figures, run

if __name__ == "__main__":
    if "--download" in sys.argv or not (RAW / "daily.parquet").exists():
        print(download())
    print(json.dumps(run(), indent=1, ensure_ascii=False, default=str))
    for p in make_figures():
        print(p)
