"""[025] IV, smile y superficie de SPY/QQQ. Antes: python scripts/download_yahoo_chains.py SPY QQQ"""
import json
import sys

import matplotlib

matplotlib.use("Agg")

from qr.studies.e025_iv_surface import make_figures, run

if __name__ == "__main__":
    out = run(force="--force" in sys.argv)
    for sym in ("SPY", "QQQ"):
        s = {k: v for k, v in out[sym].items() if k not in ("term_structure", "meta")}
        print(sym, json.dumps(s, indent=1, default=str, ensure_ascii=False))
    print("QQQ - SPY ATM 30d (pts):", round(out["qqq_menos_spy_atm30_pts"], 2))
    print("ida y vuelta:", out["roundtrip"])
    for p in make_figures():
        print(p)
