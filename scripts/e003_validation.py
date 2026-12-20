"""[003] Validación (roadmap v1, fase 3): validación estadística aplicada a los benchmarks.

Uso:  python scripts/e003_validation.py   (tarda ~1 min por el bootstrap)
"""
import sys

from qr.studies.e003_validation import run

if __name__ == "__main__":
    sys.exit(run())
