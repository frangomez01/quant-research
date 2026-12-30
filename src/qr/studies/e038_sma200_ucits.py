"""[038] SMA200 2× sobre el S&P 500 con ETF europeos, frente a SPY 2× (RESEARCH_LOG [038]).

La señal sale siempre de SPY. En cada sesión de Londres se usa el último cierre de SPY de un día ANTERIOR
y se opera al cierre de Londres; así los calendarios distintos no introducen look-ahead.
"""
from __future__ import annotations

import hashlib
import json
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

from qr.backtest.engine import BacktestResult, run_backtest
from qr.data.store import DATA_DIR, ROOT
from qr.validation.bootstrap import bootstrap_sharpe_diff
from qr.validation.report import to_jsonable
from qr.validation.stats import dsr

N_TRIALS = 126
SMA_N = 200
END = "2023-12-31"
FIN_SPREAD = 0.015
SYMBOLS = {"SPY": "SPY", "XS2D": "XS2D.L", "CSPX": "CSPX.L", "DBPG": "DBPG.DE",
           "EURUSD": "EURUSD=X", "SPXTR": "^SP500TR", "IRX": "^IRX"}
COST_BPS = {"SPY": 3.0, "XS2D": 15.0, "CSPX": 7.0}
FILE = DATA_DIR / "raw" / "e038_yahoo.parquet"


def download(path: Path = FILE) -> None:
    """Cierres ajustados diarios, con la fecha local de cada bolsa."""
    end = int(pd.Timestamp(END, tz="UTC").timestamp())
    cols = {}
    for name, sym in SYMBOLS.items():
        url = (f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.request.quote(sym)}"
               f"?period1=0&period2={end}&interval=1d&events=div%2Csplit")
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=60) as f:
            r = json.load(f)["chart"]["result"][0]
        ix = (pd.to_datetime(r["timestamp"], unit="s", utc=True)
              .tz_convert(r["meta"]["exchangeTimezoneName"]).tz_localize(None).normalize())
        s = pd.Series(r["indicators"]["adjclose"][0]["adjclose"], index=ix, dtype=float).dropna()
        cols[name] = s[~s.index.duplicated(keep="last")]
    df = pd.DataFrame(cols).sort_index().loc[:END]
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(path)
    print(df.apply(lambda c: [c.first_valid_index(), c.last_valid_index(), c.count()]).T)


def spy_signal(spy: pd.Series, n: int = SMA_N) -> pd.Series:
    """1 si cierre > SMA(n), NaN mientras no hay n cierres. Conocida al cierre de cada fecha."""
    spy = spy.dropna()
    sma = spy.rolling(n).mean()
    return (spy > sma).astype(float).where(sma.notna())


def signal_before(signal: pd.Series, dates: pd.DatetimeIndex) -> pd.Series:
    """Para cada fecha d, la última señal con fecha estrictamente anterior a d."""
    s = signal.dropna()
    pos = s.index.searchsorted(dates, side="left") - 1
    return pd.Series(np.where(pos >= 0, s.to_numpy()[np.maximum(pos, 0)], np.nan), index=dates)


def backtest(px: pd.Series, signal: pd.Series, weight: float, bps: float, rf: pd.Series,
             start: pd.Timestamp) -> BacktestResult:
    """Peso `weight` si la señal previa es 1. Opera al cierre de `px`; lo prestado paga rf + FIN_SPREAD."""
    px = px.dropna().loc[start:]
    prices = px.to_frame("x")
    target = (weight * signal_before(signal, prices.index)).to_frame("x")
    if weight == 1.0:  # sin apalancar solo se opera al cambiar la señal
        target = target.where(target.ne(target.shift(1)))
    res = run_backtest(prices, target, bps, rf, delay=0)  # el retraso ya está en signal_before
    dt = prices.index.to_series().diff().dt.days.reindex(res.returns.index) / 365.0
    held = res.weights["x"].shift(1).fillna(target["x"].fillna(0.0).iloc[0])  # el motor descarta la 1.ª fila
    res.returns = res.returns - (held - 1).clip(lower=0) * FIN_SPREAD * dt
    return res


def buy_hold(px: pd.Series, start: pd.Timestamp) -> pd.Series:
    return px.dropna().loc[start:].pct_change().iloc[1:]


def stats(r: pd.Series, rf: pd.Series) -> dict:
    """CAGR por días naturales (los calendarios de Londres y Nueva York no tienen las mismas sesiones)."""
    rf = rf.reindex(r.index).fillna(0.0)
    eq = (1 + r).cumprod()
    years = (r.index[-1] - r.index[0]).days / 365.25
    per = len(r) / years
    ex = r - rf
    m = (1 + r).groupby(r.index.to_period("M")).prod() - 1
    return {"cagr": float(eq.iloc[-1] ** (1 / years) - 1), "vol": float(r.std() * np.sqrt(per)),
            "sharpe": float(np.sqrt(per) * ex.mean() / ex.std()),
            "maxdd": float((eq / np.maximum(eq.cummax(), 1.0) - 1).min()), "peor_mes": float(m.min())}


def monthly(r: pd.Series) -> pd.Series:
    return (1 + r).groupby(r.index.to_period("M")).prod() - 1


def fidelity(base: dict, stress: dict, ref: dict) -> dict:
    c = {"cagr_1.5": base["cagr"] >= ref["cagr"] - 0.015, "maxdd_5": base["maxdd"] >= ref["maxdd"] - 0.05,
         "cagr_estres_2.5": stress["cagr"] >= ref["cagr"] - 0.025}
    return {**c, "pasa": all(c.values())}


def run(path: Path = FILE, reports_dir: Path = ROOT / "reports") -> int:
    df = pd.read_parquet(path)
    if df.index.max() > pd.Timestamp(END):
        raise ValueError("los datos entran en el holdout")
    irx = (df["IRX"].dropna() / 100).rename("rf")
    sig = spy_signal(df["SPY"])
    start = max(df[c].first_valid_index() for c in ("XS2D", "CSPX"))

    results = {}
    for k in (1, 2):
        results[f"ref_x{k}"] = backtest(df["SPY"], sig, 2.0, COST_BPS["SPY"] * k, irx, start)
        results[f"038a_x{k}"] = backtest(df["XS2D"], sig, 1.0, COST_BPS["XS2D"] * k, irx, start)
        results[f"038b_x{k}"] = backtest(df["CSPX"], sig, 2.0, COST_BPS["CSPX"] * k, irx, start)
    dbpg = (df["DBPG"] * df["EURUSD"].ffill()).where(df["DBPG"].notna())
    results["control_DBPG"] = backtest(dbpg, sig, 1.0, COST_BPS["XS2D"], irx, start)

    ref = results["ref_x1"]
    out = {k: {**stats(v.returns, v.rf), "cambios": int((v.turnover > 0.5).sum()),
               "exposicion": float((v.weights["x"] > 0).mean())} for k, v in results.items()}
    rf_spy = ref.rf
    spy_bh, xs_bh = buy_hold(df["SPY"], start), buy_hold(df["XS2D"], start)
    out["SPY B&H"] = stats(spy_bh, rf_spy)
    out["XS2D B&H"] = stats(xs_bh, results["038a_x1"].rf)

    mb, mref = monthly(spy_bh), monthly(ref.returns)
    mrf = monthly(rf_spy)
    for k in ("ref_x1", "038a_x1", "038b_x1", "control_DBPG"):
        m = monthly(results[k].returns)
        out[k]["corr_mensual_ref"] = float(m.corr(mref))
        out[k]["dsr"] = float(dsr(results[k].returns - results[k].rf, N_TRIALS))
        # mensual: los calendarios diarios de Londres y Nueva York no coinciden
        j = pd.concat([m - mrf, mb - mrf], axis=1).dropna()
        out[k]["dsharpe_vs_spy_mensual"] = bootstrap_sharpe_diff(j.iloc[:, 0], j.iloc[:, 1], 2000, 6.0, periods=12)
    out["criterios"] = {k: fidelity(out[f"{k}_x1"], out[f"{k}_x2"], out["ref_x1"]) for k in ("038a", "038b")}

    # control de datos: el fondo 2× frente a 2×índice − rf − TER, comprar y mantener
    tr = df["SPXTR"].dropna().loc[start:].pct_change().iloc[1:]
    rf_tr = rf_spy.reindex(tr.index).fillna(0.0)
    synth = stats(2 * tr - rf_tr - 0.006 / 252, rf_tr)
    out["control_datos"] = {
        "sintetico_2x_TR_cagr": synth["cagr"], "xs2d_cagr": out["XS2D B&H"]["cagr"],
        "dbpg_usd_cagr": stats(buy_hold(dbpg, start), rf_spy)["cagr"],
        "xs2d_dias_sin_cambio": float((xs_bh == 0).mean()),
        "cspx_dias_sin_cambio": float((buy_hold(df["CSPX"], start) == 0).mean()),
        "xs2d_max_abs": float(xs_bh.abs().max()),
    }
    out["meta"] = {"desde": str(start.date()), "hasta": str(ref.returns.index[-1].date()), "n": N_TRIALS,
                   "costes_pb": COST_BPS, "hash": hashlib.sha256(pd.util.hash_pandas_object(df).to_numpy().tobytes()).hexdigest()[:12]}
    reports_dir.mkdir(parents=True, exist_ok=True)
    (reports_dir / "e038_sma200_ucits.json").write_text(
        json.dumps(to_jsonable(out), indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    pd.DataFrame({k: (1 + v.returns).cumprod() for k, v in results.items() if k.endswith("_x1")}
                 ).to_csv(reports_dir / "e038_sma200_ucits_equity.csv", float_format="%.6f")
    print(json.dumps(to_jsonable(out), indent=1, ensure_ascii=False, default=str))
    return 0
