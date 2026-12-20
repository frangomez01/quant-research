"""Captura diaria de la cadena de SPY (11:00-11:30 ET), solo lectura. La lanza el Programador de tareas.

Se ejecuta varias veces al día y sale sin hacer nada fuera de la ventana, en festivos o si la
captura de hoy ya existe: así funciona también cuando España y EE. UU. cambian la hora en fechas distintas.
Registro: data/raw/options/ibkr/capture.log
"""
from __future__ import annotations

import logging
import sys

import pandas as pd

from qr.broker.chains import captured_today, coverage, fetch_chain, in_window, save_chain
from qr.broker.paper import PaperIB
from qr.data.store import DATA_DIR

SYMBOL = "SPY"
log = logging.getLogger("capture")


def main() -> int:
    now = pd.Timestamp.now(tz="UTC")
    if not in_window(now) or captured_today(SYMBOL, now):
        return 0
    folder = DATA_DIR / "raw" / "options" / "ibkr"
    folder.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(filename=folder / "capture.log", level=logging.INFO, encoding="utf-8",
                        format="%(asctime)s %(levelname)s %(message)s")
    logging.getLogger("ib_async").setLevel(logging.CRITICAL)   # sus mensajes incluyen el número de cuenta
    ib = PaperIB()
    try:
        ib.connect(clientId=18)
        df = fetch_chain(ib, SYMBOL)
        path = save_chain(df)
        log.info("%s %s", path.name, coverage(df))
        return 0
    except Exception as e:  # noqa: BLE001  tarea desatendida: todo fallo debe quedar en el registro
        log.error("captura fallida: %r", e)
        return 1
    finally:
        ib.disconnect()


if __name__ == "__main__":
    sys.exit(main())
