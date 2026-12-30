"""Paper SMA200 2× con XS2D ([016], [038]). Lo lanza el Programador de tareas; solo opera de 16:15 a 16:28 de Londres.

Si ya hubo orden hoy, las pasadas siguientes solo registran las ejecuciones y su comisión.
Uso manual:  python scripts/paper_sma200.py --dry-run   (calcula y muestra la decisión, no envía nada)
Registro: data/paper/sma200.log; diario: sma200_xs2d_journal.csv; ejecuciones: sma200_xs2d_fills.csv
"""
from __future__ import annotations

import logging
import sys

from qr.data.store import DATA_DIR
from qr.paper.sma200 import run_once

log = logging.getLogger("sma200")

if __name__ == "__main__":
    dry = "--dry-run" in sys.argv
    folder = DATA_DIR / "paper"
    folder.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(filename=None if dry else folder / "sma200.log", level=logging.INFO, encoding="utf-8",
                        format="%(asctime)s %(levelname)s %(message)s")
    logging.getLogger("ib_async").setLevel(logging.CRITICAL)
    try:
        d = run_once(dry_run=dry)
        if d is not None:
            log.info("%s", d)
    except Exception as e:  # noqa: BLE001  tarea desatendida
        log.error("fallo: %r", e)
        sys.exit(1)
