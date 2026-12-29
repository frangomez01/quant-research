"""[044] Uso: python scripts/e044_btc_4h_breakout.py (antes, scripts/download_e044.py)"""
import json

from qr.studies.e044_btc_4h_breakout import run
from qr.validation.report import to_jsonable

if __name__ == "__main__":
    print(json.dumps(to_jsonable(run()), indent=1, ensure_ascii=False, default=str))
