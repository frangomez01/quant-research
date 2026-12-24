"""[038] Descarga (si falta), verifica, marca e informa de la calidad de las cadenas de SPY."""
from qr.studies.e038_spy_chain_quality import REPORTS_DIR, run

if __name__ == "__main__":
    run()
    print((REPORTS_DIR / "e038_spy_chain_quality.md").read_text(encoding="utf-8"))
