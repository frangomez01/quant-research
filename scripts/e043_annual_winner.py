"""[043] Uso: python scripts/e043_annual_winner.py (antes, scripts/download_e043.py)"""
import json

from qr.studies.e043_annual_winner import run
from qr.validation.report import to_jsonable

if __name__ == "__main__":
    print(json.dumps(to_jsonable(run()), indent=1, ensure_ascii=False))
