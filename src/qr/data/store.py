"""Almacenamiento en parquet con holdout sellado.

data/raw/prices.parquet         descarga tal cual (formato largo)
data/processed/prices.parquet   fechas < HOLDOUT_START
data/holdout/prices.parquet     fechas >= HOLDOUT_START (no se carga por defecto)
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pandas as pd

from .quality import assert_clean, check_prices, issues_frame
from .universe import HOLDOUT_START

ROOT = Path(__file__).resolve().parents[3]
DATA_DIR = ROOT / "data"


class HoldoutError(RuntimeError):
    pass


def _paths(data_dir: Path) -> dict[str, Path]:
    return {k: data_dir / k / "prices.parquet" for k in ("raw", "processed", "holdout")}


def frame_hash(df: pd.DataFrame) -> str:
    """Hash estable del contenido, para registrar qué datos usó cada experimento."""
    h = pd.util.hash_pandas_object(df.sort_values(["ticker", "date"]).reset_index(drop=True), index=False)
    return hashlib.sha256(h.values.tobytes()).hexdigest()[:12]


def build_store(raw: pd.DataFrame, data_dir: Path = DATA_DIR,
                holdout_start: pd.Timestamp = HOLDOUT_START) -> dict:
    """Valida, guarda raw, y parte en processed/holdout. Devuelve un manifiesto."""
    issues = check_prices(raw)
    p = _paths(data_dir)
    for path in p.values():
        path.parent.mkdir(parents=True, exist_ok=True)
    # el informe se escribe antes de abortar, para poder inspeccionar los errores
    issues_frame(issues).to_csv(data_dir / "processed" / "quality_report.csv", index=False)
    assert_clean(issues)
    raw.to_parquet(p["raw"], index=False)
    is_hold = raw["date"] >= holdout_start
    raw.loc[~is_hold].to_parquet(p["processed"], index=False)
    raw.loc[is_hold].to_parquet(p["holdout"], index=False)
    manifest = {
        "holdout_start": str(holdout_start.date()),
        "tickers": sorted(raw["ticker"].unique().tolist()),
        "first_date": {t: str(g["date"].min().date()) for t, g in raw.groupby("ticker")},
        "last_date": str(raw["date"].max().date()),
        "rows_processed": int((~is_hold).sum()),
        "rows_holdout": int(is_hold.sum()),
        "hash_processed": frame_hash(raw.loc[~is_hold]),
        "warnings": len(issues),
    }
    (data_dir / "processed" / "manifest.json").write_text(json.dumps(manifest, indent=2))
    return manifest


def load_long(data_dir: Path = DATA_DIR, include_holdout: bool = False) -> pd.DataFrame:
    p = _paths(data_dir)
    df = pd.read_parquet(p["processed"])
    if include_holdout:
        df = pd.concat([df, pd.read_parquet(p["holdout"])], ignore_index=True)
    return df


def load_prices(tickers: list[str] | None = None, start: str | None = None, end: str | None = None,
                field: str = "adj_close", align: str = "intersection",
                include_holdout: bool = False, data_dir: Path = DATA_DIR,
                holdout_start: pd.Timestamp = HOLDOUT_START) -> pd.DataFrame:
    """Precios en formato ancho (fechas x tickers).

    align="intersection": solo fechas en las que cotizan todos (mezclar BTC con ETFs deja
    días de bolsa; el retorno de BTC del lunes acumula el fin de semana).
    align="union": todas las fechas, con NaN donde no hay cotización (sin rellenar).
    """
    if end is not None and pd.Timestamp(end) >= holdout_start and not include_holdout:
        raise HoldoutError(f"end={end} entra en el holdout sellado (>= {holdout_start.date()})")
    df = load_long(data_dir, include_holdout)
    if tickers is not None:
        missing = set(tickers) - set(df["ticker"])
        if missing:
            raise KeyError(f"tickers sin datos: {sorted(missing)}")
        df = df[df["ticker"].isin(tickers)]
    wide = df.pivot(index="date", columns="ticker", values=field).sort_index()
    if tickers is not None:
        wide = wide[tickers]
    if start is not None:
        wide = wide.loc[pd.Timestamp(start):]
    if end is not None:
        wide = wide.loc[:pd.Timestamp(end)]
    if align == "intersection":
        wide = wide.dropna(how="any")
    elif align != "union":
        raise ValueError("align debe ser 'intersection' o 'union'")
    return wide


def build_rf_store(rf_annual: pd.Series, data_dir: Path = DATA_DIR,
                   holdout_start: pd.Timestamp = HOLDOUT_START) -> dict:
    """Guarda el rf anual (decimal) partido en processed/holdout."""
    if (rf_annual.abs() > 0.25).any():
        raise ValueError("rf anual > 25%: ¿está en porcentaje en vez de decimal?")
    df = rf_annual.rename("rf_annual").to_frame()
    df.index.name = "date"
    is_hold = df.index >= holdout_start
    for sub, part in (("processed", df[~is_hold]), ("holdout", df[is_hold])):
        (data_dir / sub).mkdir(parents=True, exist_ok=True)
        part.to_parquet(data_dir / sub / "rf.parquet")
    return {"rf_first": str(df.index.min().date()), "rf_rows_processed": int((~is_hold).sum())}


def load_rf(data_dir: Path = DATA_DIR, include_holdout: bool = False) -> pd.Series:
    df = pd.read_parquet(data_dir / "processed" / "rf.parquet")
    if include_holdout:
        df = pd.concat([df, pd.read_parquet(data_dir / "holdout" / "rf.parquet")])
    return df["rf_annual"].sort_index()


def load_ohlc(tickers: list[str], **kw) -> dict[str, pd.DataFrame]:
    """OHLC ajustado (factor adj_close/close aplicado a open/high/low), formato ancho."""
    kw.setdefault("align", "intersection")
    close = load_prices(tickers, field="close", **kw)
    adj = load_prices(tickers, field="adj_close", **kw).reindex(close.index)
    factor = adj / close
    out = {"close": adj}
    for f in ("open", "high", "low"):
        out[f] = load_prices(tickers, field=f, **kw).reindex(close.index) * factor
    return out
