"""[027] Reevaluación en Dow y cripto con el informe estándar. --download para bajar los datos."""
import json
import sys

import matplotlib

matplotlib.use("Agg")

from qr.studies.e027_reevaluation import (
    REPORTS,
    STORE,
    comparison_markdown,
    download,
    run,
)

if __name__ == "__main__":
    if "--download" in sys.argv or not (STORE / "processed" / "prices.parquet").exists():
        print(json.dumps(download(), indent=1))
    out = run()
    md = comparison_markdown(out)
    (REPORTS / "README.md").write_text(md)
    print(md)
