"""Cadenas de opciones: descarga de Yahoo, normalización (Yahoo e IBKR), filtros, IV por
bid y ask y comprobaciones de arbitraje estático (RESEARCH_LOG [025]).

Esquema normalizado (una fila por contrato):
    symbol, ts_utc, expiration (Timestamp), T (años, ACT/365 hasta las 16:00 ET del vencimiento),
    strike, right ('C'/'P'), bid, ask, spot, source
"""
from __future__ import annotations

import json
from itertools import pairwise
from pathlib import Path

import numpy as np
import pandas as pd

from qr.data.store import DATA_DIR
from qr.options.iv import iv_deamericanized, iv_european

YAHOO_DIR = DATA_DIR / "raw" / "options" / "yahoo"
COLUMNS = ["symbol", "ts_utc", "expiration", "T", "strike", "right", "bid", "ask", "spot", "source"]


def year_fraction(ts_utc: pd.Timestamp, expiration: pd.Series) -> pd.Series:
    """Años hasta el cierre (16:00 ET) del día de vencimiento."""
    exp_close = (
        pd.to_datetime(expiration).dt.tz_localize("America/New_York") + pd.Timedelta(hours=16)
    ).dt.tz_convert("UTC")
    return (exp_close - ts_utc).dt.total_seconds() / (365.0 * 86400)


# ---------------------------------------------------------------------------
# Yahoo
# ---------------------------------------------------------------------------
def fetch_yahoo(symbol: str, max_days: int = 400) -> tuple[pd.DataFrame, dict]:
    """Descarga la cadena completa (hasta max_days) y la información de mercado.

    La hora de referencia es la de la última negociación del subyacente (en fin de semana,
    el cierre del viernes), no la de descarga.
    """
    import yfinance as yf

    tk = yf.Ticker(symbol)
    hist = tk.history(period="1y", auto_adjust=False)
    last_bar = hist.index[-1]
    ts = (last_bar.tz_convert("America/New_York").normalize() + pd.Timedelta(hours=16)).tz_convert("UTC")
    spot = float(hist["Close"].iloc[-1])
    divs = tk.dividends
    div12 = float(divs[divs.index > last_bar - pd.Timedelta(days=365)].sum()) if len(divs) else 0.0
    irx = yf.Ticker("^IRX").history(period="5d")["Close"].iloc[-1] / 100.0
    vix = yf.Ticker("^VIX").history(period="5d")["Close"].iloc[-1]
    rows = []
    for exp in tk.options:
        if (pd.Timestamp(exp) - last_bar.tz_localize(None).normalize()).days > max_days:
            break
        ch = tk.option_chain(exp)
        for right, d in (("C", ch.calls), ("P", ch.puts)):
            rows.append(
                pd.DataFrame(
                    {
                        "strike": d["strike"].astype(float),
                        "bid": d["bid"].astype(float),
                        "ask": d["ask"].astype(float),
                        "right": right,
                        "expiration": pd.Timestamp(exp),
                        "yahoo_iv": d["impliedVolatility"].astype(float),
                        "volume": d["volume"],
                        "open_interest": d["openInterest"],
                    }
                )
            )
    df = pd.concat(rows, ignore_index=True)
    df["symbol"], df["ts_utc"], df["spot"], df["source"] = symbol, ts, spot, "yahoo"
    df["T"] = year_fraction(ts, df["expiration"])
    meta = {
        "symbol": symbol,
        "ts_utc": ts.isoformat(),
        "spot": spot,
        "div_12m": div12,
        "q": float(np.log(1 + div12 / spot)),  # rentabilidad continua equivalente
        "r_irx": float(irx),
        "r": float(np.log(1 + irx)),
        "vix_close": float(vix),
    }
    return df, meta


def save_yahoo(df: pd.DataFrame, meta: dict, base: Path = YAHOO_DIR) -> Path:
    stamp = pd.Timestamp(meta["ts_utc"]).strftime("%Y%m%dT%H%M%SZ")
    folder = base / meta["symbol"]
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{stamp}.parquet"
    df.to_parquet(path, index=False)
    path.with_suffix(".json").write_text(json.dumps(meta, indent=1))
    return path


def load_yahoo(path: Path) -> tuple[pd.DataFrame, dict]:
    return pd.read_parquet(path), json.loads(Path(path).with_suffix(".json").read_text())


# ---------------------------------------------------------------------------
# IBKR ([008c])
# ---------------------------------------------------------------------------
def normalize_ibkr(raw: pd.DataFrame) -> pd.DataFrame:
    """Captura de qr.broker.chains → esquema normalizado. Spot = centro del bid/ask del
    subyacente en el instante de captura (si no hay, undPrice de IBKR)."""
    df = raw.copy()
    df["expiration"] = pd.to_datetime(df["expiration"].astype(str))
    df["ts_utc"] = pd.to_datetime(df["ts_utc"], utc=True)
    und = np.where((df["und_bid"] > 0) & (df["und_ask"] > 0), (df["und_bid"] + df["und_ask"]) / 2, df["ib_und_price"])
    df["spot"] = und
    df["T"] = year_fraction(df["ts_utc"].iloc[0], df["expiration"])
    df["source"] = "ibkr"
    df.loc[df["bid"] < 0, "bid"] = np.nan
    df.loc[df["ask"] <= 0, "ask"] = np.nan
    return df


# ---------------------------------------------------------------------------
# Filtros e IV
# ---------------------------------------------------------------------------
def forward(spot: float, T, r: float, q: float):
    return spot * np.exp((r - q) * np.asarray(T))


def quality_filter(df: pd.DataFrame, min_days: float = 2.0, max_rel_spread: float = 1.0) -> pd.DataFrame:
    """Cotización a dos lados, no cruzada, plazo mínimo y spread relativo acotado."""
    m = (
        (df["bid"] > 0)
        & (df["ask"] > df["bid"])
        & (df["T"] * 365 >= min_days)
        & ((df["ask"] - df["bid"]) / df["ask"] <= max_rel_spread)
    )
    return df[m].copy()


def add_iv(
    df: pd.DataFrame, r: float, q: float, american: bool = True, otm_only: bool = True
) -> pd.DataFrame:
    """Añade k = ln(K/F), iv_bid, iv_ask (y la EEP del ask si american)."""
    out = df.copy()
    out["F"] = forward(out["spot"].to_numpy(), out["T"].to_numpy(), r, q)
    out["k"] = np.log(out["strike"] / out["F"])
    if otm_only:
        out = out[((out["right"] == "P") & (out["k"] < 0)) | ((out["right"] == "C") & (out["k"] >= 0))].copy()
    kind = np.where(out["right"] == "C", "call", "put")
    args = (out["spot"].to_numpy(), out["strike"].to_numpy(), out["T"].to_numpy(), r, q)
    for side in ("bid", "ask"):
        px = out[side].to_numpy()
        if american:
            iv, eep = iv_deamericanized(px, *args, kind=kind)
            out[f"eep_{side}"] = eep
        else:
            iv = iv_european(px, *args, kind=kind)
        out[f"iv_{side}"] = iv
    out["iv_width"] = out["iv_ask"] - out["iv_bid"]
    out["iv_center"] = 0.5 * (out["iv_bid"] + out["iv_ask"])  # solo para describir; no operable
    out["days"] = out["T"] * 365
    return out.reset_index(drop=True)


def iv_at(smile: pd.DataFrame, k: float, col: str = "iv_center") -> float:
    """IV interpolada linealmente en k dentro de un vencimiento (NaN si k está fuera)."""
    s = smile.dropna(subset=[col]).sort_values("k")
    if len(s) < 2 or not (s["k"].min() <= k <= s["k"].max()):
        return np.nan
    return float(np.interp(k, s["k"], s[col]))


def atm_term_structure(iv: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for exp, g in iv.groupby("expiration"):
        rows.append(
            {
                "expiration": exp,
                "days": g["days"].iloc[0],
                "atm_bid": iv_at(g, 0.0, "iv_bid"),
                "atm_ask": iv_at(g, 0.0, "iv_ask"),
                "atm": iv_at(g, 0.0),
                "k-0.10": iv_at(g, -0.10),
                "k+0.05": iv_at(g, 0.05),
            }
        )
    return pd.DataFrame(rows)


def interp_days(ts: pd.DataFrame, days: float, col: str = "atm") -> float:
    """Interpolación lineal en varianza total σ²T entre los dos vencimientos que rodean."""
    s = ts.dropna(subset=[col]).sort_values("days")
    w = s[col] ** 2 * s["days"]
    if not (s["days"].min() <= days <= s["days"].max()):
        return np.nan
    return float(np.sqrt(np.interp(days, s["days"], w) / days))


# ---------------------------------------------------------------------------
# Arbitraje estático
# ---------------------------------------------------------------------------
def butterfly_arbitrage(df: pd.DataFrame, r: float, tick: float = 0.0) -> pd.DataFrame:
    """Mariposas con strikes consecutivos (K1<K2<K3) sobre calls y puts por separado.

    Ejecutable: comprar las alas al ask y vender 2·λ del centro al bid, con pesos que
    replican la convexidad para strikes no equiespaciados: w1 = (K3-K2)/(K3-K1), w3 = (K2-K1)/(K3-K1).
    Coste < -tick → arbitraje (cobras por una cartera de payoff ≥ 0).
    Con 'center' se usa el centro de la banda (no operable) a modo de comparación.
    """
    rows = []
    for (exp, right), g in df.groupby(["expiration", "right"]):
        g = g.sort_values("strike")
        K = g["strike"].to_numpy()
        bid, ask = g["bid"].to_numpy(), g["ask"].to_numpy()
        ctr = 0.5 * (bid + ask)
        for i in range(1, len(K) - 1):
            w1 = (K[i + 1] - K[i]) / (K[i + 1] - K[i - 1])
            w3 = 1 - w1
            exe = w1 * ask[i - 1] + w3 * ask[i + 1] - bid[i]
            cen = w1 * ctr[i - 1] + w3 * ctr[i + 1] - ctr[i]
            rows.append({"expiration": exp, "right": right, "K2": K[i], "cost_exec": exe, "cost_center": cen})
    out = pd.DataFrame(rows)
    out["arb_exec"] = out["cost_exec"] < -tick
    out["arb_center"] = out["cost_center"] < -tick
    return out


K_GRID_CAL = np.linspace(-0.15, 0.08, 24)


def calendar_arbitrage(iv: pd.DataFrame, k_grid=K_GRID_CAL) -> pd.DataFrame:
    """Varianza total w = σ²T debe crecer con T a k fijo.

    Ejecutable: w_ask(T1) < w_bid(T2)? No: hay arbitraje si w_bid(T1) > w_ask(T2), es decir,
    vender el corto al bid vale más (en varianza) que comprar el largo al ask. Aproximación
    en k = ln(K/F) fijo, interpolando linealmente cada smile.
    """
    exps = sorted(iv["expiration"].unique())
    rows = []
    for e1, e2 in pairwise(exps):
        g1, g2 = iv[iv["expiration"] == e1], iv[iv["expiration"] == e2]
        t1, t2 = g1["T"].iloc[0], g2["T"].iloc[0]
        for k in k_grid:
            b1, a2 = iv_at(g1, k, "iv_bid"), iv_at(g2, k, "iv_ask")
            c1, c2 = iv_at(g1, k), iv_at(g2, k)
            if np.isnan([b1, a2, c1, c2]).any():
                continue
            rows.append(
                {
                    "exp1": e1,
                    "exp2": e2,
                    "k": k,
                    "arb_exec": b1**2 * t1 > a2**2 * t2,
                    "arb_center": c1**2 * t1 > c2**2 * t2,
                }
            )
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Forward implícito por paridad put-call
# ---------------------------------------------------------------------------
def implied_forward(g: pd.DataFrame, r: float, q0: float, band: float = 0.05, n_iter: int = 2) -> dict:
    """Forward implícito de un vencimiento por paridad put-call, con r fijo.

    C - P_eu = DF·(F - K) con DF = e^{-rT} ⇒ F_K = K + (C - P_eu)/DF en cada strike a
    ±band del spot con call y put a dos lados; F = mediana (robusta a cotizaciones
    atascadas). Liberar también DF (regresión en K) está mal identificado a corto plazo:
    con datos de Yahoo daba r de -60%. Las puts son americanas: se resta su prima de
    ejercicio anticipado (EDP en su IV) y se itera. Se usa el centro de la banda porque es
    una estimación de parámetros, no un precio de ejecución. El dividendo implícito
    q = r - ln(F/S)/T absorbe dividendos, coste de préstamo y la diferencia entre el tipo
    de financiación real y el de la letra.
    """
    from qr.options.iv import early_exercise_premium

    T = float(g["T"].iloc[0])
    S = float(g["spot"].iloc[0])
    DF = float(np.exp(-r * T))
    c = g[g["right"] == "C"].set_index("strike")
    p = g[g["right"] == "P"].set_index("strike")
    K = np.array(sorted(set(c.index) & set(p.index)))
    K = K[np.abs(K / S - 1) <= band]
    out = {"T": T, "n": len(K), "r": r, "q": q0, "F": S * np.exp((r - q0) * T), "F_model": S * np.exp((r - q0) * T)}
    if len(K) < 3:
        return out
    cc = 0.5 * (c.loc[K, "bid"] + c.loc[K, "ask"]).to_numpy()
    pc = 0.5 * (p.loc[K, "bid"] + p.loc[K, "ask"]).to_numpy()
    q = q0
    eep = np.zeros(len(K))
    for _ in range(n_iter + 1):
        fk = K + (cc - (pc - eep)) / DF
        F = float(np.median(fk))
        q = r - np.log(F / S) / T
        ivp = iv_european(pc, S, K, T, r, q, "put")
        eep = np.array(
            [
                early_exercise_premium(S, k, T, r, s, q, "put", 100, 50) if np.isfinite(s) else 0.0
                for k, s in zip(K, ivp, strict=True)
            ]
        )
    out.update(q=float(q), F=F, F_iqr=float(np.subtract(*np.percentile(fk, [75, 25]))))
    return out


def add_iv_implied_forward(df: pd.DataFrame, r0: float, q0: float, **kw) -> tuple[pd.DataFrame, pd.DataFrame]:
    """add_iv vencimiento a vencimiento con r y q implícitos por paridad."""
    parts, fwd = [], []
    for exp, g in df.groupby("expiration"):
        f = implied_forward(g, r0, q0)
        f["expiration"] = exp
        fwd.append(f)
        parts.append(add_iv(g, f["r"], f["q"], **kw))
    return pd.concat(parts, ignore_index=True), pd.DataFrame(fwd)


def put_call_gap(iv: pd.DataFrame, eps: float = 0.01) -> pd.DataFrame:
    """Salto de IV en k = 0 entre la put OTM más cercana (k<0) y la call (k≥0): con el
    forward correcto debería ser ≈ 0 (la put y la call del mismo strike tienen la misma IV)."""
    rows = []
    for exp, g in iv.groupby("expiration"):
        pl = g[(g["right"] == "P") & (g["k"].between(-eps, 0))].dropna(subset=["iv_center"])
        cr = g[(g["right"] == "C") & (g["k"].between(0, eps))].dropna(subset=["iv_center"])
        if len(pl) and len(cr):
            rows.append({"expiration": exp, "days": g["days"].iloc[0],
                         "gap_pts": 100 * (cr.sort_values("k")["iv_center"].iloc[0] - pl.sort_values("k")["iv_center"].iloc[-1])})
    return pd.DataFrame(rows)
