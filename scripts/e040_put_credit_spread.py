"""[040] Put credit spread en SPY, solo desarrollo. Antes: e038_spy_chain_quality.py y e038_pricing.py."""
from qr.studies.e040_put_credit_spread import REPORTS_DIR, run

if __name__ == "__main__":
    run("desarrollo")
    print((REPORTS_DIR / "e040_desarrollo.md").read_text(encoding="utf-8"))
