"""Fase 3: validación estadística aplicada a los benchmarks.

Uso:  python scripts/phase3_validation.py   (tarda ~1 min por el bootstrap)
"""
import sys

from qr.pipeline.phase3 import run

if __name__ == "__main__":
    sys.exit(run())
