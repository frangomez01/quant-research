"""[002] Motor (roadmap v1, fase 2): B&H y carteras equiponderadas a través del motor (t+1, costes, rf).

Uso:  python scripts/download_data.py   (una vez, para bajar el rf)
      python scripts/e002_engine.py
"""
import sys

from qr.studies.e002_engine import run

if __name__ == "__main__":
    sys.exit(run())
