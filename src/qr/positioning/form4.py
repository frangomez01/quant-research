"""[032] Form 4 (SEC): compras de insiders, clasificación rutinaria/oportunista y capitalización.

Fuente: "Insider Transactions Data Sets" de la SEC (trimestrales desde 2006T1),
https://www.sec.gov/files/structureddata/data/insider-transactions-data-sets/YYYYqN_form345.zip
Acciones en circulación: API frames de XBRL (dei:EntityCommonStockSharesOutstanding).

Regla de fechas: todo evento se fecha por FILING_DATE (cuando el dato fue público), nunca
por TRANS_DATE. La clasificación de Cohen, Malloy y Pomorski (2012) solo usa operaciones
presentadas antes del evento.
"""
from __future__ import annotations

import io
import os
import time
import urllib.request
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

BASE = "https://www.sec.gov/files/structureddata/data/insider-transactions-data-sets/{q}_form345.zip"
FRAMES = "https://data.sec.gov/api/xbrl/frames/dei/EntityCommonStockSharesOutstanding/shares/CY{y}Q{n}I.json"
UA = os.environ.get("SEC_USER_AGENT", "quant-research study contact@example.org")


def _get(url: str, tries: int = 4) -> bytes:
    for k in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "identity"})
            with urllib.request.urlopen(req, timeout=120) as r:
                data = r.read()
            time.sleep(0.15)  # SEC: <10 peticiones/s
            return data
        except Exception:  # noqa: BLE001
            if k == tries - 1:
                raise
            time.sleep(2 ** k)
    raise RuntimeError(url)


def quarters(start: str = "2006q1", end: str = "2025q4") -> list[str]:
    y0, q0 = int(start[:4]), int(start[-1])
    y1, q1 = int(end[:4]), int(end[-1])
    out = []
    y, q = y0, q0
    while (y, q) <= (y1, q1):
        out.append(f"{y}q{q}")
        y, q = (y + 1, 1) if q == 4 else (y, q + 1)
    return out


def parse_quarter(zbytes: bytes) -> pd.DataFrame:
    """Operaciones P y S no derivadas de Form 4 originales, una fila por (operación, insider)."""
    z = zipfile.ZipFile(io.BytesIO(zbytes))

    def rd(name, cols):
        return pd.read_csv(z.open(f"{name}.tsv"), sep="\t", usecols=cols, dtype=str,
                           quoting=3, on_bad_lines="skip", encoding="latin-1")

    sub = rd("SUBMISSION", ["ACCESSION_NUMBER", "FILING_DATE", "DOCUMENT_TYPE", "ISSUERCIK",
                            "ISSUERTRADINGSYMBOL"])
    sub = sub[sub["DOCUMENT_TYPE"] == "4"]
    own = rd("REPORTINGOWNER", ["ACCESSION_NUMBER", "RPTOWNERCIK", "RPTOWNER_RELATIONSHIP"])
    tr = rd("NONDERIV_TRANS", ["ACCESSION_NUMBER", "SECURITY_TITLE", "TRANS_DATE", "TRANS_CODE",
                               "TRANS_SHARES", "TRANS_PRICEPERSHARE", "TRANS_ACQUIRED_DISP_CD"])
    tr = tr[tr["TRANS_CODE"].isin(["P", "S"])]
    df = tr.merge(sub, on="ACCESSION_NUMBER").merge(own, on="ACCESSION_NUMBER")
    out = pd.DataFrame({
        "accession": df["ACCESSION_NUMBER"],
        "filing_date": pd.to_datetime(df["FILING_DATE"], format="%d-%b-%Y", errors="coerce"),
        "trans_date": pd.to_datetime(df["TRANS_DATE"], format="%d-%b-%Y", errors="coerce"),
        "issuer_cik": pd.to_numeric(df["ISSUERCIK"], errors="coerce").astype("Int64"),
        "ticker": df["ISSUERTRADINGSYMBOL"].str.strip().str.upper(),
        "owner_cik": pd.to_numeric(df["RPTOWNERCIK"], errors="coerce").astype("Int64"),
        "relationship": df["RPTOWNER_RELATIONSHIP"].fillna(""),
        "security": df["SECURITY_TITLE"].fillna("").str.slice(0, 60),
        "code": df["TRANS_CODE"],
        "shares": pd.to_numeric(df["TRANS_SHARES"], errors="coerce"),
        "price": pd.to_numeric(df["TRANS_PRICEPERSHARE"], errors="coerce"),
        "ad": df["TRANS_ACQUIRED_DISP_CD"],
    })
    return out.dropna(subset=["filing_date", "issuer_cik", "owner_cik"])


def download_transactions(out: Path, start="2006q1", end="2025q4") -> pd.DataFrame:
    out.mkdir(parents=True, exist_ok=True)
    parts = []
    for q in quarters(start, end):
        f = out / f"tx_{q}.parquet"
        if not f.exists():
            parse_quarter(_get(BASE.format(q=q))).to_parquet(f, index=False)
        parts.append(pd.read_parquet(f))
    return pd.concat(parts, ignore_index=True)


def download_shares(out: Path, y0=2009, y1=2025) -> pd.DataFrame:
    """Acciones en circulación por CIK y trimestre (periodo del dato, no publicación)."""
    f = out / "shares_frames.parquet"
    if f.exists():
        return pd.read_parquet(f)
    import json
    rows = []
    for y in range(y0, y1 + 1):
        for n in range(1, 5):
            try:
                d = json.loads(_get(FRAMES.format(y=y, n=n)))
            except Exception:  # noqa: BLE001
                continue
            for r in d.get("data", []):
                rows.append((int(r["cik"]), pd.Timestamp(r["end"]), float(r["val"])))
    s = pd.DataFrame(rows, columns=["cik", "period_end", "shares"])
    s.to_parquet(f, index=False)
    return s


# ---------------------------------------------------------------- clasificación

def is_insider(rel: pd.Series) -> pd.Series:
    """Directivo o consejero (no basta con ser accionista del 10%)."""
    return rel.str.contains("Officer|Director", case=False, regex=True)


def classify_insiders(tx: pd.DataFrame) -> pd.DataFrame:
    """Cohen-Malloy-Pomorski causal por (insider, año del evento).

    Para el año Y usa solo operaciones de los años Y-3, Y-2, Y-1 (presentadas antes de Y, salvo
    las de diciembre de Y-1 presentadas en enero de Y: se descartan por fecha de presentación).
    rutinario: operó el mismo mes natural en cada uno de los 3 años.
    oportunista: operó en cada uno de los 3 años y no es rutinario.
    Devuelve columnas owner_cik, year, has_history, routine.
    """
    t = tx[["owner_cik", "trans_date", "filing_date"]].dropna().copy()
    t["ty"] = t["trans_date"].dt.year
    t["tm"] = t["trans_date"].dt.month
    t["fy"] = t["filing_date"].dt.year
    t = t.drop_duplicates(["owner_cik", "ty", "tm", "fy"])
    years = range(int(t["ty"].min()) + 3, int(t["fy"].max()) + 1)
    out = [pd.DataFrame({"owner_cik": pd.Series(dtype="Int64"), "year": pd.Series(dtype=int),
                         "has_history": pd.Series(dtype=bool), "routine": pd.Series(dtype=bool)})]
    for Y in years:
        w = t[(t["ty"] >= Y - 3) & (t["ty"] <= Y - 1) & (t["fy"] < Y)]
        yrs = w.groupby("owner_cik")["ty"].nunique()
        hist = yrs[yrs == 3].index
        m = w[w["owner_cik"].isin(hist)].groupby(["owner_cik", "tm"])["ty"].nunique()
        routine = m[m == 3].reset_index()["owner_cik"].unique()
        df = pd.DataFrame({"owner_cik": hist, "year": Y})
        df["has_history"] = True
        df["routine"] = df["owner_cik"].isin(routine)
        out.append(df)
    return pd.concat(out, ignore_index=True)


def build_events(tx: pd.DataFrame, min_value: float = 10_000.0) -> pd.DataFrame:
    """Eventos (emisor, fecha de presentación) de compras en mercado abierto de insiders.

    Columnas: issuer_cik, ticker, filing_date, trans_date (primera), price (media ponderada),
    value, n_insiders, opportunistic (algún insider oportunista), nonroutine (ningún insider
    rutinario comprando; incluye insiders sin historia).
    """
    cls = classify_insiders(tx)
    p = tx[(tx["code"] == "P") & (tx["ad"] == "A") & is_insider(tx["relationship"])].copy()
    p = p[(p["shares"] > 0) & (p["price"] > 0)]
    p = p.drop_duplicates(["accession", "owner_cik", "trans_date", "shares", "price"])
    # una compra conjunta (varios dueños en un mismo Form 4) no se duplica en valor
    p["value"] = p["shares"] * p["price"]
    p["year"] = p["filing_date"].dt.year
    p = p.merge(cls, on=["owner_cik", "year"], how="left")
    p["has_history"] = p["has_history"].fillna(False).astype(bool)
    p["routine"] = p["routine"].fillna(False).astype(bool)
    p["opp"] = p["has_history"] & ~p["routine"]
    p["ticker"] = p["ticker"].fillna("")
    # valor por Form 4 una sola vez (las filas conjuntas repiten la operación)
    v = p.drop_duplicates(["accession", "trans_date", "shares", "price"])
    g_v = v.groupby(["issuer_cik", "filing_date"]).agg(
        value=("value", "sum"), shares=("shares", "sum"), trans_date=("trans_date", "min"))
    g_o = p.groupby(["issuer_cik", "filing_date"]).agg(
        ticker=("ticker", lambda s: s.mode().iat[0] if len(s.mode()) else ""),
        n_insiders=("owner_cik", "nunique"), any_opp=("opp", "any"), any_routine=("routine", "any"))
    ev = g_v.join(g_o).reset_index()
    ev["price"] = ev["value"] / ev["shares"]
    ev["opportunistic"] = ev["any_opp"]
    ev["nonroutine"] = ~ev["any_routine"]
    ev = ev[(ev["value"] >= min_value) & (ev["ticker"].str.match(r"^[A-Z]{1,5}$"))]
    return ev.drop(columns=["any_opp", "any_routine"]).sort_values("filing_date").reset_index(drop=True)


def shares_asof(events: pd.DataFrame, shares: pd.DataFrame, lag_quarters: int = 2) -> pd.Series:
    """Acciones en circulación con periodo cerrado ≥ lag_quarters trimestres antes del evento."""
    s = shares.sort_values("period_end")
    e = events[["issuer_cik", "filing_date"]].copy()
    e["cutoff"] = (e["filing_date"] - pd.offsets.QuarterEnd(lag_quarters)).astype("datetime64[ns]")
    e["_i"] = np.arange(len(e))
    e = e.sort_values("cutoff")
    s2 = s.rename(columns={"cik": "issuer_cik"}).astype({"issuer_cik": "int64"})
    s2["period_end"] = s2["period_end"].astype("datetime64[ns]")
    e["issuer_cik"] = e["issuer_cik"].astype("int64")
    m = pd.merge_asof(e, s2, left_on="cutoff", right_on="period_end", by="issuer_cik",
                      direction="backward", tolerance=pd.Timedelta(days=550))
    return m.sort_values("_i")["shares"].to_numpy()
