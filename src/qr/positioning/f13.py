"""13F (SEC EDGAR): descarga, parseo, mapeo CUSIP → ticker y señal de altas/aumentos ([028]).

Regla de fechas: cada 13F-HR cuenta desde su fecha de PRESENTACIÓN (filingDate), nunca desde
el fin del trimestre (reportDate). Las enmiendas (13F-HR/A) se ignoran.

Red: sec.gov y api.openfigi.com no son accesibles desde la nube del proyecto; la descarga se
ejecuta en el PC (``scripts/download_13f.py``). La SEC exige un User-Agent con un contacto:
se lee de la variable de entorno SEC_USER_AGENT ("Nombre email").
Almacén: data/raw/13f/<cik>/<accession>.xml, data/raw/13f/filings.csv, data/raw/13f/cusip_map.csv.
"""
from __future__ import annotations

import json
import os
import time
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
import pandas as pd

from qr.data.store import DATA_DIR

RAW = DATA_DIR / "raw" / "13f"

# (nombre pre-registrado, CIK, subcadena que debe aparecer en el nombre de EDGAR).
# Un fondo puede tener varios CIK (entidad sucesora): Appaloosa Management LP → Appaloosa LP (2016),
# Ruane, Cunniff & Goldfarb Inc → L.P. (2018). Los trimestres repetidos se deduplican en download_all.
FUNDS: list[tuple[str, int, str]] = [
    ("Berkshire Hathaway", 1067983, "BERKSHIRE HATHAWAY"),
    ("Pershing Square", 1336528, "PERSHING SQUARE"),
    ("Baupost", 1061768, "BAUPOST"),
    ("Appaloosa", 1656456, "APPALOOSA"),
    ("Appaloosa", 1006438, "APPALOOSA"),
    ("Greenlight", 1079114, "GREENLIGHT"),
    ("Third Point", 1040273, "THIRD POINT"),
    ("Lone Pine", 1061165, "LONE PINE"),
    ("Viking Global", 1103804, "VIKING GLOBAL"),
    ("Tiger Global", 1167483, "TIGER GLOBAL"),
    ("Maverick", 934639, "MAVERICK"),
    ("Coatue", 1135730, "COATUE"),
    ("Duquesne Family Office", 1536411, "DUQUESNE"),
    ("Glenview", 1138995, "GLENVIEW"),
    ("Akre", 1112520, "AKRE"),
    ("ValueAct", 1418814, "VALUEACT"),
    ("Icahn", 921669, "ICAHN"),
    ("Fairholme", 1056831, "FAIRHOLME"),
    ("Harris Associates", 813917, "HARRIS ASSOCIATES"),
    ("Dodge & Cox", 200217, "DODGE & COX"),
    ("Southeastern", 807985, "SOUTHEASTERN"),
    ("Tweedy Browne", 732905, "TWEEDY"),
    ("First Eagle", 1325447, "FIRST EAGLE"),
    ("Ruane Cunniff", 728014, "RUANE"),
    ("Ruane Cunniff", 1720792, "RUANE"),
    ("Davis Selected Advisers", 1036325, "DAVIS SELECTED"),
    ("Markel", 1096343, "MARKEL"),
]

INCREASE_RATIO = 1.5
# códigos de bolsa de EE. UU. en OpenFIGI (compuesto US y bolsas concretas)
US_EXCH = {"US", "UN", "UW", "UQ", "UA", "UR", "UP", "UV", "UF", "UD", "UT", "UM", "UB", "UC", "UX", "PQ"}


# ---------------------------------------------------------------------------
# Descarga (solo en el PC)
# ---------------------------------------------------------------------------
def _ua() -> str:
    ua = os.environ.get("SEC_USER_AGENT")
    if not ua:
        raise RuntimeError('define SEC_USER_AGENT="Nombre email" (la SEC lo exige)')
    return ua


def _get(url: str, pause: float = 0.15) -> bytes:
    """GET con User-Agent y pausa (límite de la SEC: 10 peticiones/s)."""
    req = urllib.request.Request(url, headers={"User-Agent": _ua(), "Accept-Encoding": "identity"})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                data = r.read()
            time.sleep(pause)
            return data
        except Exception:
            if attempt == 3:
                raise
            time.sleep(2 ** attempt)
    raise RuntimeError("inalcanzable")


def submissions(cik: int) -> dict:
    return json.loads(_get(f"https://data.sec.gov/submissions/CIK{cik:010d}.json"))


def list_13f(cik: int) -> tuple[str, pd.DataFrame]:
    """Nombre en EDGAR y tabla de 13F-HR (sin enmiendas) con fechas de presentación."""
    sub = submissions(cik)
    frames = [pd.DataFrame(sub["filings"]["recent"])]
    for f in sub["filings"].get("files", []):
        frames.append(pd.DataFrame(json.loads(_get(f"https://data.sec.gov/submissions/{f['name']}"))))
    df = pd.concat(frames, ignore_index=True)
    df = df[df["form"] == "13F-HR"][["accessionNumber", "filingDate", "reportDate"]].copy()
    df["cik"] = cik
    return sub.get("name", ""), df


def infotable_url(cik: int, accession: str) -> str | None:
    """URL del XML de la information table de un 13F (formato XML desde 2013-Q2)."""
    acc = accession.replace("-", "")
    idx = json.loads(_get(f"https://www.sec.gov/Archives/edgar/data/{cik}/{acc}/index.json"))
    names = [i["name"] for i in idx["directory"]["item"]]
    xmls = [n for n in names if n.lower().endswith(".xml") and "primary_doc" not in n.lower()]
    if not xmls:
        return None
    pref = [n for n in xmls if "info" in n.lower()] or xmls
    return f"https://www.sec.gov/Archives/edgar/data/{cik}/{acc}/{pref[0]}"


def download_all(raw: Path = RAW, since: str = "2013-06-01", until: str = "2023-12-31") -> pd.DataFrame:
    """Descarga los 13F-HR de los FUNDS. Idempotente: no repite los XML ya guardados."""
    raw.mkdir(parents=True, exist_ok=True)
    rows, log = [], []
    for name, cik, must in FUNDS:
        try:
            edgar_name, f = list_13f(cik)
        except Exception as e:  # noqa: BLE001
            log.append({"fondo": name, "cik": cik, "estado": f"error submissions: {e!r}"})
            continue
        if must.upper() not in edgar_name.upper():
            log.append({"fondo": name, "cik": cik, "estado": f"nombre no coincide: {edgar_name}"})
            continue
        f = f[(f["filingDate"] >= since) & (f["filingDate"] <= until)]
        for r in f.itertuples():
            path = raw / str(cik) / f"{r.accessionNumber}.xml"
            if not path.exists():
                url = infotable_url(cik, r.accessionNumber)
                if url is None:
                    continue
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(_get(url))
            rows.append({"fondo": name, "cik": cik, "edgar_name": edgar_name, "accession": r.accessionNumber,
                         "filing_date": r.filingDate, "report_date": r.reportDate, "file": f"{cik}/{path.name}"})
        log.append({"fondo": name, "cik": cik, "estado": f"ok {len(f)} 13F-HR", "edgar_name": edgar_name})
    filings = dedupe_filings(pd.DataFrame(rows))
    filings.to_csv(raw / "filings.csv", index=False)
    pd.DataFrame(log).to_csv(raw / "download_log.csv", index=False)
    return filings


def ticker_ok(h: pd.DataFrame) -> pd.Series:
    """Ticker utilizable: acción ordinaria/REIT/ADR, normalizado al formato de Yahoo (BRK/B → BRK-B)."""
    ok = h["ticker"].notna() & h["sec_type"].fillna("").str.contains("Common|REIT|ADR", case=False)
    t = h["ticker"].where(ok).str.replace("/", "-", regex=False).str.replace(" ", "-", regex=False)
    return t.where(t.str.fullmatch(r"[A-Z]{1,5}([.\-][A-Z]{1,2})?", na=False))


def export_public(h: pd.DataFrame, raw: Path = RAW) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Versión sin CUSIP (licenciados) para subir al repo público: posiciones por ticker y acciones
    calculadas con todas las posiciones (para descartar altas falsas por cambio de CUSIP)."""
    h = h.copy()
    h["ticker"] = ticker_ok(h)
    acts = actions(h)
    pub = (h.dropna(subset=["ticker"]).groupby(["fondo", "filing_date", "report_date", "ticker"], as_index=False)
           [["shares", "value"]].sum())
    pub.to_parquet(raw / "holdings_tickers.parquet", index=False)
    acts.to_parquet(raw / "actions.parquet", index=False)
    return pub, acts


def dedupe_filings(filings: pd.DataFrame) -> pd.DataFrame:
    """Un 13F por (fondo, trimestre): si dos CIK del mismo fondo presentan el mismo trimestre,
    se queda la primera presentación (la información estaba disponible desde entonces)."""
    if filings.empty:
        return filings
    f = filings.sort_values(["fondo", "report_date", "filing_date", "cik"])
    return f.drop_duplicates(["fondo", "report_date"], keep="first").reset_index(drop=True)


# ---------------------------------------------------------------------------
# Parseo
# ---------------------------------------------------------------------------
def parse_infotable(xml: bytes | str) -> pd.DataFrame:
    """infoTable → cusip, issuer, shares (solo SH, sin put/call), value."""
    root = ET.fromstring(xml)
    rows = []
    for it in root.iter():
        if not it.tag.endswith("infoTable"):
            continue
        d = {}
        for ch in it.iter():
            tag = ch.tag.split("}")[-1]
            if ch.text and ch.text.strip():
                d[tag] = ch.text.strip()
        if d.get("putCall"):
            continue
        if d.get("sshPrnamtType", "SH") != "SH":
            continue
        rows.append({"cusip": d.get("cusip", "").upper(), "issuer": d.get("nameOfIssuer", ""),
                     "shares": float(d.get("sshPrnamt", "nan")), "value": float(d.get("value", "nan"))})
    df = pd.DataFrame(rows, columns=["cusip", "issuer", "shares", "value"])
    # un mismo CUSIP puede aparecer en varias líneas (varios gestores dentro del fondo)
    return df.groupby("cusip", as_index=False).agg(issuer=("issuer", "first"), shares=("shares", "sum"), value=("value", "sum"))


def load_holdings(raw: Path = RAW) -> pd.DataFrame:
    """Todas las posiciones: fondo, filing_date, report_date, cusip, shares."""
    filings = pd.read_csv(raw / "filings.csv", parse_dates=["filing_date", "report_date"])
    parts = []
    for r in filings.itertuples():
        h = parse_infotable((raw / r.file).read_bytes())
        h["fondo"], h["filing_date"], h["report_date"] = r.fondo, r.filing_date, r.report_date
        parts.append(h)
    return pd.concat(parts, ignore_index=True)


# ---------------------------------------------------------------------------
# CUSIP → ticker (OpenFIGI, en el PC)
# ---------------------------------------------------------------------------
def map_cusips(cusips: list[str], raw: Path = RAW, api_key: str | None = None,
               retry_unmapped: bool = True) -> pd.DataFrame:
    """Mapea CUSIP a ticker con OpenFIGI (primero exchCode=US). Cachea en cusip_map.csv.

    Con retry_unmapped, los CUSIP sin ticker en caché se vuelven a pedir sin filtro de bolsa
    (recupera parte de los dados de baja o con cotización principal fuera de EE. UU.)."""
    path = raw / "cusip_map.csv"
    done = pd.read_csv(path, dtype=str) if path.exists() else pd.DataFrame(columns=["cusip", "ticker", "name", "sec_type"])
    todo = sorted(set(cusips) - set(done["cusip"]))
    full = _figi_pass(todo, done, path, api_key, us_only=True)
    if retry_unmapped:
        # se repiten también los del pase global sin bolsa registrada (versión previa, sin filtro de bolsa)
        stale = (full["pase"] == "global") & full.get("exch", pd.Series(index=full.index, dtype=object)).isna() \
            if "pase" in full.columns else pd.Series(False, index=full.index)
        miss = set(full.loc[full["ticker"].isna() | stale, "cusip"]) & set(cusips)
        if "pase" in full.columns:
            done_global = (full["pase"] == "global") & ~stale
            miss -= set(full.loc[done_global, "cusip"])
        miss = sorted(miss)
        if miss:
            keep = full[~full["cusip"].isin(miss)]
            full = _figi_pass(miss, keep, path, api_key, us_only=False)
    return full


def _figi_pass(todo: list[str], done: pd.DataFrame, path: Path, api_key: str | None, us_only: bool) -> pd.DataFrame:
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["X-OPENFIGI-APIKEY"] = api_key
    batch = 100 if api_key else 10
    pause = 0.25 if api_key else 2.5
    out = []
    for i in range(0, len(todo), batch):
        chunk = todo[i : i + batch]
        q = [{"idType": "ID_CUSIP", "idValue": c, **({"exchCode": "US"} if us_only else {})} for c in chunk]
        body = json.dumps(q).encode()
        req = urllib.request.Request("https://api.openfigi.com/v3/mapping", data=body, headers=headers)
        for attempt in range(5):
            try:
                with urllib.request.urlopen(req, timeout=30) as r:
                    res = json.loads(r.read())
                break
            except Exception:  # noqa: BLE001
                time.sleep(10 * (attempt + 1))
        else:
            continue
        for c, item in zip(chunk, res, strict=True):
            data = item.get("data") or [{}]
            if not us_only:
                # solo líneas de bolsas de EE. UU.: un ticker extranjero (TG7, EXK, ABMDEUR…) puede
                # coincidir con el de otra empresa en Yahoo (p. ej. TD Ameritrade → AMT)
                us = [x for x in data if x.get("exchCode") in US_EXCH and x.get("marketSector") == "Equity"]
                data = us or [{"exchCode": "-"}]
            d = data[0]
            out.append({"cusip": c, "ticker": d.get("ticker"), "name": d.get("name"), "sec_type": d.get("securityType"),
                        "pase": "us" if us_only else "global", "exch": d.get("exchCode")})
        time.sleep(pause)
        if out and len(out) % 500 < batch:
            pd.concat([done, pd.DataFrame(out)]).to_csv(path, index=False)
    full = pd.concat([done, pd.DataFrame(out)], ignore_index=True)
    full.to_csv(path, index=False)
    return full


# ---------------------------------------------------------------------------
# Señal punto en el tiempo
# ---------------------------------------------------------------------------
def actions(holdings: pd.DataFrame, ratio: float = INCREASE_RATIO) -> pd.DataFrame:
    """Por fondo y 13F: alta (prev 0 → >0) o aumento (≥ ratio × prev) de cada valor.

    El primer 13F de cada fondo no genera acciones (no hay con qué comparar). Recibe TODAS las
    posiciones (también las sin ticker): una "alta" cuyo emisor (CUSIP de 6 dígitos o nombre)
    ya estaba en el 13F anterior es un cambio de CUSIP o de mapeo, no una compra, y se descarta.
    """
    h = holdings[holdings["shares"] > 0].copy()
    h["c6"] = h["cusip"].str[:6] if "cusip" in h.columns else h["ticker"]
    h["nm"] = h["issuer"].fillna("").str.upper().str.replace(r"[^A-Z0-9]", "", regex=True).str[:10] \
        if "issuer" in h.columns else h["c6"]
    out = []
    for fondo, g in h.groupby("fondo"):
        dates = sorted(g["filing_date"].unique())
        prev = prev_ids = None
        for d in dates:
            gd = g[g["filing_date"] == d]
            cur = gd.dropna(subset=["ticker"]).set_index("ticker")["shares"]
            cur = cur.groupby(level=0).sum()
            if prev is not None:
                p = prev.reindex(cur.index).fillna(0.0)
                new = cur.index[p == 0]
                if prev_ids is not None:  # cambio de CUSIP/ticker del mismo emisor: no es alta
                    ids = g[(g["filing_date"] == d) & g["ticker"].isin(new)].groupby("ticker")[["c6", "nm"]].first()
                    seen = ids["c6"].isin(prev_ids[0]) | ids["nm"].isin(prev_ids[1])
                    new = new.difference(ids.index[seen])
                inc = cur.index[(p > 0) & (cur >= ratio * p)]
                for t in new:
                    out.append({"fondo": fondo, "filing_date": d, "ticker": t, "accion": "alta"})
                for t in inc:
                    out.append({"fondo": fondo, "filing_date": d, "ticker": t, "accion": "aumento"})
            prev = cur
            prev_ids = (set(gd["c6"]), set(gd["nm"]) - {""})
    return pd.DataFrame(out, columns=["fondo", "filing_date", "ticker", "accion"])


def latest_filing_asof(filings: pd.DataFrame, t: pd.Timestamp) -> pd.Series:
    """Fecha del último 13F presentado ≤ t por fondo."""
    f = filings[filings["filing_date"] <= t]
    return f.groupby("fondo")["filing_date"].max()


def signal_panel(holdings: pd.DataFrame, acts: pd.DataFrame, dates: pd.DatetimeIndex,
                 kinds: tuple[str, ...] = ("alta", "aumento")) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(señal, universo) en cada fecha: nº de fondos con acción en su último 13F ≤ t, y si el
    valor está en alguna cartera según los últimos 13F ≤ t. Solo usa filing_date ≤ t."""
    filings = holdings[["fondo", "filing_date"]].drop_duplicates()
    a = acts[acts["accion"].isin(kinds)]
    sig, uni = {}, {}
    for t in dates:
        last = latest_filing_asof(filings, t)
        if last.empty:
            sig[t], uni[t] = pd.Series(dtype=float), pd.Series(dtype=bool)
            continue
        key = pd.MultiIndex.from_arrays([last.index, last.values])
        hold = holdings.set_index(["fondo", "filing_date"])
        cur = hold[hold.index.isin(key) & (hold["shares"] > 0)]
        uni[t] = pd.Series(True, index=pd.Index(cur["ticker"].dropna().unique()))
        aa = a.set_index(["fondo", "filing_date"])
        aa = aa[aa.index.isin(key)]
        sig[t] = aa.groupby("ticker").size().astype(float)
    S = pd.DataFrame(sig).T.fillna(0.0)
    U = pd.DataFrame(uni).T.fillna(False).astype(bool)
    S = S.reindex(columns=U.columns.union(S.columns), fill_value=0.0)
    U = U.reindex(columns=S.columns, fill_value=False)
    S.index.name = U.index.name = "date"
    return S, U


def holders_panel(holdings: pd.DataFrame, dates: pd.DatetimeIndex) -> pd.DataFrame:
    """Nº de fondos que tienen cada valor según su último 13F presentado ≤ t (sin información de compras)."""
    filings = holdings[["fondo", "filing_date"]].drop_duplicates()
    hold = holdings[holdings["shares"] > 0].set_index(["fondo", "filing_date"])
    out = {}
    for t in dates:
        last = latest_filing_asof(filings, t)
        key = pd.MultiIndex.from_arrays([last.index, last.values])
        out[t] = hold[hold.index.isin(key)].groupby("ticker").size().astype(float)
    H = pd.DataFrame(out).T.fillna(0.0)
    H.index.name = "date"
    return H


def momentum_targets(prices: pd.DataFrame, universe: pd.DataFrame, signal: pd.DataFrame | None,
                     top: int = 20, lookback: int = 252, skip: int = 21, min_signal: float = 1.0) -> pd.DataFrame:
    """Pesos mensuales (primer día de negociación del mes, con datos ≤ ese día):
    top-N por momentum 12-1 dentro del universo (y con señal ≥ min_signal si signal no es None)."""
    mom = prices.shift(skip) / prices.shift(lookback) - 1
    month = prices.index.to_period("M")
    first = ~pd.Series(month, index=prices.index).duplicated().to_numpy()
    out = pd.DataFrame(np.nan, index=prices.index, columns=prices.columns)
    for d in prices.index[first]:
        u_rows = universe.index[universe.index < d]  # 13F conocidos antes del día de cálculo
        if len(u_rows) == 0:
            continue
        ud = u_rows[-1]
        elig = universe.loc[ud].reindex(prices.columns, fill_value=False).astype(bool) & mom.loc[d].notna()
        if signal is not None:
            s = signal.loc[ud].reindex(prices.columns, fill_value=0.0)
            with_sig = elig & (s >= min_signal)
            pick_from = with_sig if with_sig.sum() > 0 else elig
            m = mom.loc[d][pick_from]
            k = min(top, int(with_sig.sum())) if with_sig.sum() > 0 else 0
            chosen = m.nlargest(k).index if k > 0 else m.index[:0]
        else:
            chosen = mom.loc[d][elig].nlargest(top).index
        out.loc[d] = 0.0  # sin candidatos: caja
        if len(chosen) == 0:
            continue
        out.loc[d, chosen] = 1.0 / len(chosen)
    return out
