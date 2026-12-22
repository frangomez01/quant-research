"""[035] Barras de 5 minutos en horario regular (RTH) desde IBKR, solo lectura y reanudables.

- Un archivo por mes: data/raw/ibkr/5m/<TICKER>/<AAAAMM>.parquet. Al relanzar se salta lo guardado.
- Un timeout o un error no se guarda como "mes vacío": se reintenta y, si persiste, se para.
- El holdout está sellado: pedir fechas >= HOLDOUT_START exige allow_holdout=True.
- Horas en UTC, marcadas al INICIO de cada barra (convención de IBKR). TRADES: ajustado por splits.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from qr.data.calendar import sessions
from qr.data.store import DATA_DIR
from qr.data.universe import HOLDOUT_START

from .history import Pacer

DIR_5M = DATA_DIR / "raw" / "ibkr" / "5m"
COLUMNS = ["time", "open", "high", "low", "close", "volume"]
INFO = frozenset({2104, 2106, 2107, 2108, 2119, 2158})
NO_DATA = ("no data", "ha generado datos")      # Gateway responde en el idioma de su configuración


class DownloadError(RuntimeError):
    """IBKR no respondió o devolvió un error distinto de "sin datos"."""


def month_ends(start: str, end: str, allow_holdout: bool = False) -> list[pd.Timestamp]:
    """Primer día del mes siguiente a cada mes de [start, end), del más reciente al más antiguo."""
    if pd.Timestamp(end) > pd.Timestamp(HOLDOUT_START) and not allow_holdout:
        raise ValueError(f"holdout sellado: end <= {HOLDOUT_START}")
    return list(pd.date_range(pd.Timestamp(start), pd.Timestamp(end), freq="MS")[1:][::-1])


def request(ib, contract, end: pd.Timestamp, duration: str, pacer: Pacer) -> pd.DataFrame:
    errors: list[str] = []

    def on_error(req_id, code, msg, *_):
        if code not in INFO:
            errors.append(f"{code} {msg}")

    ib.errorEvent += on_error
    try:
        pacer.wait()
        raw = ib.reqHistoricalData(contract, endDateTime=end.strftime("%Y%m%d-00:00:00"), durationStr=duration,
                                   barSizeSetting="5 mins", whatToShow="TRADES", useRTH=True, formatDate=2, timeout=120)
    finally:
        ib.errorEvent -= on_error
    if not raw and not any(k in " ".join(errors).lower() for k in NO_DATA):
        raise DownloadError("; ".join(errors) or "sin respuesta (timeout)")
    df = pd.DataFrame([(b.date, float(b.open), float(b.high), float(b.low), float(b.close), float(b.volume))
                       for b in raw or []], columns=COLUMNS)
    df["time"] = pd.to_datetime(df["time"], utc=True)
    return df


def in_month(df: pd.DataFrame, end: pd.Timestamp) -> pd.DataFrame:
    lo, hi = (end - pd.DateOffset(months=1)).tz_localize("UTC"), end.tz_localize("UTC")
    df = df[(df["time"] >= lo) & (df["time"] < hi)]
    return df.drop_duplicates("time").sort_values("time").reset_index(drop=True)


def request_month(ib, contract, end: pd.Timestamp, pacer: Pacer) -> pd.DataFrame:
    """Barras del mes que termina en `end` (exclusivo)."""
    return fill_start(ib, contract, in_month(request(ib, contract, end, "1 M", pacer), end), end, pacer)


def misses_start(df: pd.DataFrame, end: pd.Timestamp) -> bool:
    """IBKR cuenta "1 M" como 30 días: en los meses de 31 puede faltar la primera sesión."""
    if df.empty:
        return False
    s = sessions()
    first = s[s >= end - pd.DateOffset(months=1)][0]
    return bool(df["time"].min().tz_localize(None).normalize() > first)


def fill_start(ib, contract, df: pd.DataFrame, end: pd.Timestamp, pacer: Pacer) -> pd.DataFrame:
    if not misses_start(df, end):
        return df
    head = request(ib, contract, end - pd.DateOffset(months=1) + pd.Timedelta(days=7), "1 W", pacer)
    return in_month(pd.concat([head, df]), end)


def download(ib, contract, name: str, start: str, end: str, pacer: Pacer, allow_holdout: bool = False,
             root: Path = DIR_5M, max_empty: int = 4, retries: int = 3, log=print) -> int:
    folder = root / name
    folder.mkdir(parents=True, exist_ok=True)
    empty = total = 0
    for t in month_ends(start, end, allow_holdout):
        path = folder / f"{t - pd.Timedelta(days=1):%Y%m}.parquet"
        saved = pd.read_parquet(path) if path.exists() else None
        if saved is not None and not misses_start(saved, t):
            df = saved
        else:
            for attempt in range(retries + 1):
                try:
                    df = (request_month(ib, contract, t, pacer) if saved is None
                          else fill_start(ib, contract, saved, t, pacer))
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
