"""[033] Fase 0: sondea y descarga velas de 1 min de NQ/ES en IBKR (Gateway paper, solo lectura).

Uso:  python scripts/e033_download_ibkr.py --probe        # permisos y fecha más antigua, ~1 min
      python scripts/e033_download_ibkr.py                # descarga; reanudable
Salida: data/raw/ibkr/1m/<serie>/*.parquet, status.json y download.log. clientId 33.
Orden: futuros y después CFD, alternando años de NQ y ES. Si Gateway se cae, reconecta solo.
"""
from __future__ import annotations

import argparse
import sys
import time
from itertools import zip_longest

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

YEAR = pd.Timedelta(days=364)   # múltiplo de 7: todos los bloques caen en sábado


def by_years(job: tuple) -> list[tuple]:
    c, name, what, start, end = job
    out = []
    while end > start:
        out.append((c, name, what, max(start, end - YEAR), end))
        end -= YEAR
    return out


def probe_cfds(ib, req, now, end, status, denied, log) -> list[tuple]:
    jobs = []
    for root in CFDS:
        if f"CFD_{root}" in denied:
            continue
        c = cfd(ib, root)
        for what in ("TRADES", "MIDPOINT"):   # MIDPOINT solo si no hay TRADES
            name = f"CFD_{root}_{what}"
            head, err = req.head(c, what)
            st = status["series"].setdefault(name, {})
            st.update(contract=f"{c.symbol} conId={c.conId}", head=str(head), head_errors=err)
            try:
                st["probe_bars"] = n = len(req.bars(c, what, now, "1 D"))
            except HistoryPermissionError as e:
                st["error"], n = f"sin permiso: {e}", 0
            except TransientError as e:
                st["error"], n = str(e), 0
            log(f"{name}: {st}")
            if n:
                jobs.append((c, name, what, head or pd.Timestamp("2005-01-01", tz="UTC"), end))
                break
    # alternando años de NQ y ES: si se corta, lo bajado sirve por parejas
    return [j for pair in zip_longest(*map(by_years, jobs)) for j in pair if j]


def probe_futures(ib, req, now, end, status, denied, log) -> list[tuple]:
    jobs = []
    for root in CFDS:
        if f"FUT_{root}" in denied:
            continue
        chain = quarterlies(ib, root)
        log(f"{root}: {len(chain)} trimestrales, " + ", ".join(c.lastTradeDateOrContractMonth for c in chain))
        today = f"{now:%Y%m%d}"
        live = [c for c in chain if c.lastTradeDateOrContractMonth >= today][:1]
        old = [c for c in chain if c.lastTradeDateOrContractMonth < today]
        st = status["series"].setdefault(f"FUT_{root}", {})
        st["contracts"] = len(chain)
        try:
            st["probe_bars"] = len(req.bars(live[0], "TRADES", now, "1 D"))
        except HistoryPermissionError as e:
            st["error"] = f"sin permiso: {e}"
            denied.add(f"FUT_{root}")
            log(f"FUT_{root}: {st}")
            continue
        for c in reversed(old + live):
            exp = pd.Timestamp(c.lastTradeDateOrContractMonth, tz="UTC")
            stop = min(end, last_saturday(exp + pd.Timedelta(days=7)))
            # desde ~4 meses antes de vencer: cubre el trimestre en que es el contrato activo
            jobs.append((c, f"FUT_{root}_{exp:%Y%m%d}", "TRADES", exp - pd.Timedelta(days=125), stop))
    return jobs


def run(a, status: dict, denied: set, log) -> bool:
    """Una conexión. True si no queda nada pendiente."""
    now = pd.Timestamp.now(tz="UTC")
    end = last_saturday(now)
    done = True
    ib = PaperIB()
    try:
        ib.connect(port=a.port, clientId=33, timeout=20)
        req = Requester(ib)
        jobs = []
        if a.only != "cfd":
            jobs += probe_futures(ib, req, now, end, status, denied, log)
        if a.only != "fut":
            jobs += probe_cfds(ib, req, now, end, status, denied, log)
        if a.probe:
            return True
        for c, name, what, start, stop in jobs:
            if name in denied:
                continue
            try:
                download(req, c, name, what, start, stop, log=log)
            except HistoryPermissionError as e:
                log(f"{name}: sin permiso, no se reintenta: {e}")
                denied.add(name)
                status["series"].setdefault(name, {})["error"] = f"sin permiso: {e}"
            except TransientError as e:
                log(f"{name}: bloque interrumpido, se retomará: {e}")
                done = False
                if not ib.isConnected():
                    raise ConnectionError("Gateway desconectado") from e
        return done
    finally:
        write_status(status)
        ib.disconnect()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=4002)
    ap.add_argument("--probe", action="store_true")
    ap.add_argument("--only", choices=["cfd", "fut"])
    ap.add_argument("--attempts", type=int, default=100, help="reconexiones, una cada 5 min")
    a = ap.parse_args()
    IB_1M.mkdir(parents=True, exist_ok=True)
    status: dict = {"run": str(pd.Timestamp.now(tz="UTC")), "series": {}}
    denied: set[str] = set()
    with open(IB_1M / "download.log", "a", encoding="utf-8") as logf:
        def log(msg: str) -> None:
            line = f"{pd.Timestamp.now():%Y-%m-%d %H:%M:%S} {msg}"
            print(line, flush=True)
            logf.write(line + "\n")
            logf.flush()

        for i in range(1 if a.probe else a.attempts):
            try:
                if run(a, status, denied, log):
                    log("FIN")
                    return 0
            except (OSError, TimeoutError, TransientError) as e:   # incluye ConnectionError
                log(f"intento {i + 1}: {type(e).__name__}: {e}")
            if not a.probe:
                time.sleep(300)
    print("sin terminar: relanzar para continuar")
    return 1


if __name__ == "__main__":
    sys.exit(main())
