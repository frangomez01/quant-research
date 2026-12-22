"""[033] Velas de 1 minuto de NQ/ES en IBKR: CFD sobre índice y futuros trimestrales, solo lectura.

- Cada petición es una semana y un archivo: data/raw/ibkr/1m/<serie>/<fin AAAAMMDD>.parquet. Al
  relanzar se salta lo guardado.
- Un error de permisos para la serie y no se reintenta. Un corte o un timeout no se guarda como
  "semana vacía": se lanza TransientError y se retoma relanzando.
- Los futuros se guardan por vencimiento. No se usa el continuo.
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
from ib_async import CFD, Future

from qr.broker.history import Pacer
from qr.data.store import DATA_DIR

IB_1M = DATA_DIR / "raw" / "ibkr" / "1m"
CFDS = {"NQ": "IBUST100", "ES": "IBUS500"}
PERMISSION = ("permission", "not subscribed", "subscription", "not allowed", "not available for",
              "permiso", "suscri")
NO_DATA = ("no data", "no ha generado datos")   # Gateway responde en el idioma de la cuenta


class HistoryPermissionError(RuntimeError):
    pass


class TransientError(RuntimeError):
    pass


def classify(errors: list[str]) -> str:
    """'permission', 'empty' u 'other' según los mensajes que IBKR mandó durante la petición."""
    text = " | ".join(errors).lower()
    if any(k in text for k in PERMISSION):
        return "permission"
    if any(k in text for k in NO_DATA):
        return "empty"
    return "other"


class Requester:
    """Peticiones históricas con pausas y con los errores de IBKR asociados a cada una."""

    INFO = frozenset({2104, 2106, 2107, 2108, 2119, 2158})

    def __init__(self, ib, pacer: Pacer | None = None):
        self.ib, self.pacer, self.errors = ib, pacer or Pacer(sleep=ib.sleep), []
        ib.errorEvent += self._on_error

    def _on_error(self, req_id, code, msg, *_):
        if code not in self.INFO:
            self.errors.append(f"{code} {msg}")

    def head(self, contract, what: str) -> tuple[pd.Timestamp | None, list[str]]:
        self.pacer.wait()
        self.errors.clear()
        r = self.ib.reqHeadTimeStamp(contract, whatToShow=what, useRTH=False, formatDate=2)
        ts = pd.Timestamp(r) if r else None
        if ts is not None:
            ts = ts.tz_localize("UTC") if ts.tzinfo is None else ts.tz_convert("UTC")
        return ts, list(self.errors)

    def bars(self, contract, what: str, end: pd.Timestamp, duration: str = "1 W") -> pd.DataFrame:
        self.pacer.wait()
        self.errors.clear()
        raw = self.ib.reqHistoricalData(contract, endDateTime=end.strftime("%Y%m%d-%H:%M:%S"),
                                        durationStr=duration, barSizeSetting="1 min", whatToShow=what,
                                        useRTH=False, formatDate=2, timeout=180)
        if not raw:
            kind = classify(self.errors)
            if kind == "permission":
                raise HistoryPermissionError(self.errors[-1])
            if kind != "empty":
                raise TransientError("; ".join(self.errors) or "sin respuesta (timeout)")
        df = pd.DataFrame([(b.date, float(b.open), float(b.high), float(b.low), float(b.close), float(b.volume))
                           for b in raw or []], columns=["time", "open", "high", "low", "close", "volume"])
        df["time"] = pd.to_datetime(df["time"], utc=True)
        return df


def last_saturday(now: pd.Timestamp) -> pd.Timestamp:
    """Último sábado 00:00 UTC ya pasado: los bloques semanales caen siempre en las mismas fechas."""
    d = now.normalize()
    return d - pd.Timedelta(days=(d.weekday() - 5) % 7)


def download(req: Requester, contract, name: str, what: str, start: pd.Timestamp, end: pd.Timestamp,
             root: Path = IB_1M, max_empty: int = 4, retries: int = 2, log=print) -> int:
    """De `end` hacia atrás hasta `start` o hasta `max_empty` semanas vacías. Devuelve nº de velas."""
    folder = root / name
    folder.mkdir(parents=True, exist_ok=True)
    t, empty, total = end, 0, 0
    while t > start and empty < max_empty:
        path = folder / f"{t:%Y%m%d}.parquet"
        if path.exists():
            df = pd.read_parquet(path)
        else:
            for attempt in range(retries + 1):
                try:
                    df = req.bars(contract, what, t)
                    break
                except TransientError as e:
                    log(f"{name} {t:%Y-%m-%d}: fallo transitorio {attempt + 1}: {e}")
                    if attempt == retries:
                        raise
                    req.ib.sleep(30)
            tmp = path.with_suffix(".tmp")
            df.to_parquet(tmp, index=False)
            tmp.replace(path)
            log(f"{name} {t:%Y-%m-%d}: {len(df)} velas")
        total += len(df)
        empty = 0 if len(df) else empty + 1
        t -= pd.Timedelta(days=7)
    return total


def load(name: str, root: Path = IB_1M) -> pd.DataFrame:
    parts = [p for p in map(pd.read_parquet, sorted((root / name).glob("*.parquet"))) if len(p)]
    if not parts:
        raise FileNotFoundError(f"sin velas en {root / name}")
    return pd.concat(parts).drop_duplicates("time").set_index("time").sort_index()


def cfd(ib, root: str):
    (c,) = ib.qualifyContracts(CFD(CFDS[root], "SMART", "USD"))
    return c


def quarterlies(ib, root: str) -> list:
    """Vencimientos trimestrales (3, 6, 9, 12), incluidos los expirados que IBKR conserve."""
    det = ib.reqContractDetails(Future(root, exchange="CME", currency="USD", includeExpired=True))
    cs = [d.contract for d in det if int(d.contract.lastTradeDateOrContractMonth[4:6]) in (3, 6, 9, 12)]
    for c in cs:
        c.includeExpired = True
    return sorted(cs, key=lambda c: c.lastTradeDateOrContractMonth)


def write_status(status: dict, root: Path = IB_1M) -> None:
    root.mkdir(parents=True, exist_ok=True)
    (root / "status.json").write_text(json.dumps(status, indent=2, ensure_ascii=False), encoding="utf-8")
