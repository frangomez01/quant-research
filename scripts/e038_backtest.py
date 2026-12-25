"""[038] Fase 3: regla base en la muestra de desarrollo. Antes: e038_spy_chain_quality.py y e038_pricing.py."""
import json

from qr.studies.e038_backtest import run

if __name__ == "__main__":
    r = run("desarrollo")
    r.pop("_res")
    print(json.dumps(r, indent=1, ensure_ascii=False, default=float))
