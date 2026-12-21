"""[035] Barras de 5 minutos en horario regular (RTH) desde IBKR, solo lectura y reanudables.

- Un archivo por mes: data/raw/ibkr/5m/<TICKER>/<AAAAMM>.parquet. Al relanzar se salta lo guardado.
- Un timeout o un error no se guarda como "mes vacío": se reintenta y, si persiste, se para.
- El holdout está sellado: pedir fechas >= HOLDOUT_START exige allow_holdout=True.
- Horas en UTC, marcadas al INICIO de cada barra (convención de IBKR). TRADES: ajustado por splits.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from qr.data.store import DATA_DIR
from qr.data.universe import HOLDOUT_START

from .history import Pacer

DIR_5M = DATA_DIR / "raw" / "ibkr" / "5m"
COLUMNS = ["time", "open", "high", "low", "close", "volume"]
INFO = frozenset({2104, 2106, 2107, 2108, 2119, 2158})


class DownloadError(RuntimeError):
    """IBKR no respondió o devolvió un error distinto de "sin datos"."""


def month_ends(start: str, end: str, allow_holdout: bool = False) -> list[pd.Timestamp]:
    """Primer día del mes siguiente a cada mes de [start, end), del más reciente al más antiguo."""
    if pd.Timestamp(end) > pd.Timestamp(HOLDOUT_START) and not allow_holdout:
        raise ValueError(f"holdout sellado: end <= {HOLDOUT_START}")
    return list(pd.date_range(pd.Timestamp(start), pd.Timestamp(end), freq="MS")[1:][::-1])


def request_month(ib, contract, end: pd.Timestamp, pacer: Pacer) -> pd.DataFrame:
    """Barras del mes que termina en `end` (exclusivo)."""
    errors: list[str] = []

    def on_error(req_id, code, msg, *_):
        if code not in INFO:
            errors.append(f"{code} {msg}")

    ib.errorEvent += on_error
    try:
        pacer.wait()
        raw = ib.reqHistoricalData(contract, endDateTime=end.strftime("%Y%m%d-00:00:00"), durationStr="1 M",
                                   barSizeSetting="5 mins", whatToShow="TRADES", useRTH=True, formatDate=2, timeout=120)
    finally:
        ib.errorEvent -= on_error
    if not raw and "no data" not in " ".join(errors).lower():
        raise DownloadError("; ".join(errors) or "sin respuesta (timeout)")
    df = pd.DataFrame([(b.date, float(b.open), float(b.high), float(b.low), float(b.close), float(b.volume))
                       for b in raw or []], columns=COLUMNS)
    df["time"] = pd.to_datetime(df["time"], utc=True)
    lo = (end - pd.DateOffset(months=1)).tz_localize("UTC")
    return df[(df["time"] >= lo) & (df["time"] < end.tz_localize("UTC"))].reset_index(drop=True)


def download(ib, contract, name: str, start: str, end: str, pacer: Pacer, allow_holdout: bool = False,
             root: Path = DIR_5M, max_empty: int = 4, retries: int = 3, log=print) -> int:
    folder = root / name
    folder.mkdir(parents=True, exist_ok=True)
    empty = total = 0
    for t in month_ends(start, end, allow_holdout):
        path = folder / f"{t - pd.Timedelta(days=1):%Y%m}.parquet"
        if path.exists():
            df = pd.read_parquet(path)
        else:
            for attempt in range(retries + 1):
                try:
                    df = request_month(ib, contract, t, pacer)
                    break
                except DownloadError as e:
                    log(f"{path.stem}: fallo {attempt + 1}: {e}")
                    if attempt == retries:
                        raise
                    ib.sleep(60)
            tmp = path.with_suffix(".tmp")
            df.to_parquet(tmp, index=False)
            tmp.replace(path)
            log(f"{name} {path.stem}: {len(df)} barras")
        total += len(df)
        empty = 0 if len(df) else empty + 1
        if empty >= max_empty:
            log(f"{max_empty} meses vacíos seguidos: fin de la historia")
            break
    return total


def load(name: str, root: Path = DIR_5M) -> pd.DataFrame:
    parts = [p for p in map(pd.read_parquet, sorted((root / name).glob("*.parquet"))) if len(p)]
    if not parts:
        raise FileNotFoundError(f"sin barras en {root / name}")
    return pd.concat(parts).drop_duplicates("time").set_index("time").sort_index()
