"""Índices de estrategia de Cboe (PUT, BXMD, CNDR, CLL...) y VIX: descarga, almacén y carga.

Son el proxy histórico barato para estrategias con opciones (RESEARCH_LOG [007]).
Cautelas que cualquier estudio debe arrastrar:
- Son índices BRUTOS: sin comisiones ni spread. PUT, BXM(D), CLL y PPUT venden/compran a VWAP
  de 11:30-12:00 ET; CNDR y BFLY usan la media de bid y ask antes de las 11:00 (el mid). Las
  reglas del proyecto obligan a cobrar costes encima.
- Se liquidan contra la SOQ de apertura (SPX europeo, cash-settled). SPY es americano y con
  entrega física: asignación anticipada y dividendos no aparecen en el índice.

Almacén: data/raw/cboe/<SÍMBOLO>.csv tal cual llega; la carga corta en HOLDOUT_START.
"""
from __future__ import annotations

import io
from pathlib import Path

import pandas as pd

from .store import DATA_DIR, HoldoutError
from .universe import HOLDOUT_START

CBOE_URL = "https://cdn.cboe.com/api/global/us_indices/daily_prices/{symbol}_History.csv"


def cboe_path(symbol: str, data_dir: Path = DATA_DIR) -> Path:
    return data_dir / "raw" / "cboe" / f"{symbol}.csv"


def download_cboe(symbols: list[str], data_dir: Path = DATA_DIR, refresh: bool = False) -> dict[str, Path]:
    """Descarga los CSV de Cboe. Única función de este módulo que toca la red."""
    import urllib.request

    out = {}
    for s in symbols:
        path = cboe_path(s, data_dir)
        if path.exists() and not refresh:
            out[s] = path
            continue
        req = urllib.request.Request(CBOE_URL.format(symbol=s), headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=60) as r:
            text = r.read().decode("utf-8", errors="replace")
        parse_cboe_csv(text, s)  # falla aquí, antes de guardar, si el formato no se entiende
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        out[s] = path
    return out


def parse_cboe_csv(text: str, symbol: str) -> pd.Series:
    """Serie de cierres diarios. Tolera líneas de aviso antes de la cabecera y los dos formatos
    habituales de Cboe: `DATE,<SÍMBOLO>` y `DATE,OPEN,HIGH,LOW,CLOSE`."""
    lines = text.splitlines()
    start = next((i for i, ln in enumerate(lines) if ln.strip().upper().startswith("DATE")), None)
    if start is None:
        raise ValueError(f"{symbol}: no encuentro la cabecera DATE en el CSV de Cboe")
    df = pd.read_csv(io.StringIO("\n".join(lines[start:])))
    df.columns = [c.strip().upper() for c in df.columns]
    col = next((c for c in (symbol.upper(), "CLOSE", "PRICE") if c in df.columns), None)
    if col is None:
        if df.shape[1] != 2:
            raise ValueError(f"{symbol}: columnas no reconocidas {list(df.columns)}")
        col = df.columns[1]
    s = pd.Series(pd.to_numeric(df[col], errors="coerce").to_numpy(),
                  index=pd.to_datetime(df["DATE"], format="mixed"), name=symbol)
    s = s[s > 0].dropna()
    s = s[~s.index.duplicated(keep="last")].sort_index()
    s.index = s.index.normalize()
    if len(s) < 250:
        raise ValueError(f"{symbol}: solo {len(s)} filas válidas")
    return s


def load_cboe(symbols: list[str], data_dir: Path = DATA_DIR, end: str | None = None,
              include_holdout: bool = False, holdout_start: pd.Timestamp = HOLDOUT_START) -> pd.DataFrame:
    """Niveles diarios en formato ancho (unión de fechas, sin rellenar), cortados antes del holdout."""
    if end is not None and pd.Timestamp(end) >= holdout_start and not include_holdout:
        raise HoldoutError(f"end={end} entra en el holdout sellado (>= {holdout_start.date()})")
    cols = {}
    for s in symbols:
        path = cboe_path(s, data_dir)
        if not path.exists():
            raise FileNotFoundError(f"{path}: ejecuta antes scripts/e007_options_proxy.py --download")
        cols[s] = parse_cboe_csv(path.read_text(encoding="utf-8"), s)
    wide = pd.DataFrame(cols).sort_index()
    if not include_holdout:
        wide = wide.loc[wide.index < holdout_start]
    if end is not None:
        wide = wide.loc[:pd.Timestamp(end)]
    return wide


def sampling_days(s: pd.Series) -> float:
    """Mediana de días naturales entre observaciones: ~1 diario, ~30 mensual."""
    return float(s.dropna().index.to_series().diff().dt.days.median())
