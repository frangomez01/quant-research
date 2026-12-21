"""[033] Fase 0: sondea y descarga velas de 1 min de NQ/ES en IBKR (Gateway paper, solo lectura).

Uso:  python scripts/e033_download_ibkr.py --probe        # permisos y fecha más antigua, ~1 min
      python scripts/e033_download_ibkr.py                # descarga; reanudable
Salida: data/raw/ibkr/1m/<serie>/*.parquet, status.json y download.log. clientId 33.
"""
from __future__ import annotations

import argparse
import sys

import pandas as pd

from qr.broker.index_history import (
    CFDS,
    IB_1M,
    HistoryPermissionError,
    Requester,
    TransientError,
    cfd,
    download,
    last_saturday,
    quarterlies,
    write_status,
)
from qr.broker.paper import PaperIB


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=4002)
    ap.add_argument("--probe", action="store_true")
    ap.add_argument("--only", choices=["cfd", "fut"])
    a = ap.parse_args()
    IB_1M.mkdir(parents=True, exist_ok=True)
    now = pd.Timestamp.now(tz="UTC")
    end = last_saturday(now)
    status: dict = {"run": str(now), "series": {}}

    with open(IB_1M / "download.log", "a", encoding="utf-8") as logf:
        def log(msg: str) -> None:
            line = f"{pd.Timestamp.now():%Y-%m-%d %H:%M:%S} {msg}"
            print(line, flush=True)
            logf.write(line + "\n")
            logf.flush()

        ib = PaperIB()
        ib.connect(port=a.port, clientId=33, timeout=20)
        req = Requester(ib)
        jobs = []
        try:
            for root in CFDS if a.only != "fut" else ():
                c = cfd(ib, root)
                if c is None:
                    log(f"CFD {CFDS[root]}: IBKR no lo reconoce: {req.errors}")
                    status["series"][f"CFD_{root}"] = {"error": "contrato no reconocido"}
                    continue
                for what in ("TRADES", "MIDPOINT"):
                    name = f"CFD_{root}_{what}"
                    head, err = req.head(c, what)
                    st = status["series"][name] = {"contract": f"{c.symbol} conId={c.conId}", "head": str(head),
                                                   "head_errors": err}
                    try:
                        df = req.bars(c, what, now, "1 D")
                        st["probe_bars"] = len(df)
                    except (HistoryPermissionError, TransientError) as e:
                        st["error"] = f"{type(e).__name__}: {e}"
                        df = []
                    log(f"{name}: {st}")
                    if len(df):
                        jobs.append((c, name, what, head or pd.Timestamp("2005-01-01", tz="UTC"), end))
                        break   # MIDPOINT solo si no hay TRADES
            for root in CFDS if a.only != "cfd" else ():
                chain = quarterlies(ib, root)
                log(f"{root}: {len(chain)} trimestrales, " + ", ".join(c.lastTradeDateOrContractMonth for c in chain))
                live = [c for c in chain if c.lastTradeDateOrContractMonth >= f"{now:%Y%m%d}"][:1]
                old = [c for c in chain if c.lastTradeDateOrContractMonth < f"{now:%Y%m%d}"]
                try:
                    df = req.bars(live[0], "TRADES", now, "1 D")
                    log(f"FUT_{root}: con permiso, {len(df)} velas de prueba")
                    status["series"][f"FUT_{root}"] = {"probe_bars": len(df), "contracts": len(chain)}
                except (HistoryPermissionError, TransientError) as e:
                    log(f"FUT_{root}: {type(e).__name__}: {e}")
                    status["series"][f"FUT_{root}"] = {"error": f"{type(e).__name__}: {e}", "contracts": len(chain)}
                    continue
                for c in reversed(old + live):
                    exp = pd.Timestamp(c.lastTradeDateOrContractMonth, tz="UTC")
                    stop = min(end, last_saturday(exp + pd.Timedelta(days=7)))
                    # desde ~4 meses antes de vencer: cubre el trimestre en que es el contrato activo
                    jobs.append((c, f"FUT_{root}_{exp:%Y%m%d}", "TRADES", exp - pd.Timedelta(days=125), stop))
            write_status(status)
            if a.probe:
                return 0
            for c, name, what, start, stop in jobs:
                try:
                    status["series"].setdefault(name, {})["bars"] = download(req, c, name, what, start, stop, log=log)
                except HistoryPermissionError as e:
                    log(f"{name}: sin permiso, no se reintenta: {e}")
                    status["series"].setdefault(name, {})["error"] = str(e)
                except TransientError as e:
                    log(f"{name}: interrumpida, relanzar para continuar: {e}")
                    status["series"].setdefault(name, {})["error"] = f"interrumpida: {e}"
                write_status(status)
            log("FIN")
        finally:
            write_status(status)
            ib.disconnect()
    return 0


if __name__ == "__main__":
    sys.exit(main())
