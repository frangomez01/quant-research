"""[039] Batería de casos de respuesta conocida para el proceso de validación (no usa datos reales).

Uso:  python scripts/e039_known_answers.py   (unos minutos con 4 procesos)
"""
import sys

from qr.studies.e039_known_answers import run

if __name__ == "__main__":
    sys.exit(run())
