"""Prueba mínima de IBKR paper: conectar, resumen de cuenta, cotización y cadena. No envía órdenes.

Uso:  python scripts/ibkr_check.py                 # IB Gateway paper (4002)
      python scripts/ibkr_check.py --port 7497     # TWS paper
Salida: data/raw/options/ibkr/<SÍMBOLO>/<hora UTC>.parquet
"""
from __future__ import annotations

import argparse
import sys

from qr.broker.chains import coverage, fetch_chain, fetch_spot, save_chain
from qr.broker.paper import PaperIB, PaperOnlyError, mask

TAGS = ("NetLiquidation", "TotalCashValue", "BuyingPower")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=4002)
    ap.add_argument("--symbol", default="SPY")
    ap.add_argument("--expirations", type=int, default=2)
    ap.add_argument("--width", type=float, default=0.03, help="strikes a ±width del precio")
    a = ap.parse_args()

    ib = PaperIB()
    try:
        ib.connect(port=a.port)
    except PaperOnlyError as e:
        print(f"RECHAZADO: {e}")
        return 2
    except (OSError, TimeoutError) as e:
        print(f"Sin conexión en el puerto {a.port} ({e!r}). ¿Está abierto Gateway/TWS en modo paper?")
        return 1
    try:
        print("Cuenta paper:", ", ".join(mask(x) for x in ib.managedAccounts()))
        for v in ib.accountSummary():
            if v.tag in TAGS:
                print(f"  {v.tag}: {v.value} {v.currency}")
        _, t = fetch_spot(ib, a.symbol)
        print(f"{a.symbol}: bid={t.bid} ask={t.ask} last={t.last} close={t.close} tipo={t.marketDataType}")
        df = fetch_chain(ib, a.symbol, a.expirations, a.width)
        print("Cadena:", coverage(df))
        print("Guardada en", save_chain(df))
    except LookupError as e:
        print(f"Datos no disponibles: {e}")
        return 3
    finally:
        ib.disconnect()
    return 0


if __name__ == "__main__":
    sys.exit(main())
