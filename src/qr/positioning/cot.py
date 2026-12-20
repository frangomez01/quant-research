"""COT de la CFTC (informe legacy, solo futuros) indexado por la fecha en que era público.

Fuente: API oficial https://publicreporting.cftc.gov (conjunto 6dca-aqww), histórico desde 1986.

Fecha de disponibilidad (`available_from`), a partir de la fecha del dato (martes):
- Normal: tercera sesión de NYSE posterior (viernes; lunes si hay un festivo por medio).
  Se publica a las 15:30 ET, antes del cierre, y el motor ejecuta en la sesión siguiente.
- Cierres del gobierno de 2013, 2018-19 y 2025 e incidente de ION de 2023: fin de la puesta al
  día, para todos los informes atrasados (conservador: algunos salieron antes).
- Antes de octubre de 2000 se suma una semana: entonces no se publicaba cada semana.

Límite: la API da los datos ya corregidos, no los publicados en su día.
"""
from __future__ import annotations

import json
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

from qr.data.calendar import sessions
from qr.data.store import DATA_DIR

URL = "https://publicreporting.cftc.gov/resource/6dca-aqww.json"
# mercado -> {código CFTC: peso}. El E-mini (50 USD/punto) vale 1/5 del contrato grande (250 USD/punto).
MARKETS: dict[str, dict[str, float]] = {
    "SPY": {"138741": 1.0, "13874A": 0.2},
    "GLD": {"088691": 1.0},
    "USO": {"067651": 1.0},
}
FIELDS = {"open_interest_all": "oi", "noncomm_positions_long_all": "nc_long",
          "noncomm_positions_short_all": "nc_short", "comm_positions_long_all": "c_long",
          "comm_positions_short_all": "c_short"}
WEEKLY_SINCE = pd.Timestamp("2000-10-01")
DELAYED = [("2013-10-01", "2013-10-29", "2013-11-08"), ("2018-12-24", "2019-02-26", "2019-03-08"),
           ("2023-01-31", "2023-03-14", "2023-03-31"), ("2025-09-30", "2025-12-22", "2025-12-31")]


def fetch_cot(code: str) -> pd.DataFrame:
    """Serie de un contrato por fecha de informe."""
    q = urllib.parse.urlencode({
        "$select": ",".join(["report_date_as_yyyy_mm_dd", *FIELDS]),
        "$where": f"cftc_contract_market_code='{code}'", "$order": "report_date_as_yyyy_mm_dd", "$limit": 50000})
    with urllib.request.urlopen(f"{URL}?{q}", timeout=60) as r:
        rows = json.load(r)
    df = pd.DataFrame(rows).rename(columns={"report_date_as_yyyy_mm_dd": "report_date", **FIELDS})
    df["report_date"] = pd.to_datetime(df["report_date"]).dt.normalize()
    df[list(FIELDS.values())] = df[list(FIELDS.values())].astype(float)
    if df["report_date"].duplicated().any():
        raise ValueError(f"{code}: fechas de informe repetidas")
    return df.set_index("report_date").sort_index()


def combine(parts: dict[str, pd.DataFrame], weights: dict[str, float]) -> pd.DataFrame:
    """Suma contratos del mismo subyacente en unidades del contrato grande."""
    return pd.concat([parts[c] * w for c, w in weights.items()]).groupby(level=0).sum().sort_index()


def available_from(report_dates: pd.DatetimeIndex) -> pd.DatetimeIndex:
    s = sessions()
    base = report_dates + pd.to_timedelta(np.where(report_dates < WEEKLY_SINCE, 7, 0), unit="D")
    out = pd.Series(s[s.searchsorted(base, side="right") + 2], index=report_dates)
    for first, last, ready in DELAYED:
        late = (report_dates >= first) & (report_dates <= last)
        out[late] = out[late].clip(lower=pd.Timestamp(ready))
    return pd.DatetimeIndex(out)


def features(raw: pd.DataFrame, window: str = "1095D", min_obs: int = 70) -> pd.DataFrame:
    """Posición neta / interés abierto y su percentil a 3 años, indexados por fecha de disponibilidad.

    Percentil = fracción de la ventana (incluido el dato actual) menor o igual que el dato actual.
    """
    net = pd.DataFrame({"nc": (raw["nc_long"] - raw["nc_short"]) / raw["oi"],
                        "c": (raw["c_long"] - raw["c_short"]) / raw["oi"]})
    pct = net.rolling(window, min_periods=min_obs).rank(pct=True)
    full = net.index >= net.index[0] + pd.Timedelta(window)
    out = pd.concat([net, pct.where(pd.Series(full, index=net.index)).add_suffix("_pct")], axis=1)
    out.insert(0, "report_date", out.index)
    out.index = available_from(raw.index).rename("available")
    # con varios informes el mismo día manda el más reciente, y uno atrasado nunca pisa a otro posterior
    out = out.sort_values("report_date").sort_index(kind="stable")
    out = out[out["report_date"] >= out["report_date"].cummax()]
    return out[~out.index.duplicated(keep="last")]


def build_cot(data_dir: Path = DATA_DIR, fetch=fetch_cot) -> dict[str, pd.DataFrame]:
    out = {}
    for d in ("raw", "processed"):
        (data_dir / d / "cot").mkdir(parents=True, exist_ok=True)
    for name, weights in MARKETS.items():
        parts = {}
        for code in weights:
            parts[code] = fetch(code)
            parts[code].to_parquet(data_dir / "raw" / "cot" / f"{code}.parquet")
        out[name] = features(combine(parts, weights))
        out[name].to_parquet(data_dir / "processed" / "cot" / f"{name}.parquet")
    return out


def load_cot(name: str, data_dir: Path = DATA_DIR) -> pd.DataFrame:
    return pd.read_parquet(data_dir / "processed" / "cot" / f"{name}.parquet")
