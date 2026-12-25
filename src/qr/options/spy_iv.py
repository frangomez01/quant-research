"""IV y griegas de las cadenas de SPY recalculadas desde bid/ask ([038], fase 2).

- Se invierte Black-Scholes-Merton sobre el forward implícito por paridad de cada vencimiento:
  q = r - ln(F/S)/T absorbe dividendos y coste de financiación. No se usa ningún campo calculado del fichero.
- T = días naturales hasta la última sesión operable / 365 (cotización y vencimiento son ambos al cierre).
- bid, ask y medio se invierten por separado. Las griegas se evalúan en la IV del medio.
- **Aproximación europea.** SPY es americana. En una call solo compensa ejercer justo antes de un dividendo;
  en una put, cuando los intereses del strike superan el valor temporal. `call_one_dividend` y
  `qr.options.iv.early_exercise_premium` miden cuánto importa.
- Sin IV: filas marcadas, dte = 0, vencimientos sin forward (menos de 3 pares o más de 400 días) y precios
  fuera de las cotas (casi siempre muy dentro de dinero, donde el valor temporal es menor que la horquilla).
"""
from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

from qr.options.iv import iv_european
from qr.options.pricing import bs_greeks, bs_price

GREEKS = ("delta", "gamma", "vega", "theta", "rho")


def add_iv_greeks(df: pd.DataFrame) -> pd.DataFrame:
    """Espera type, strike, spot, bid, ask, mid, dte, r, forward. Añade q, iv_bid, iv_ask, iv y griegas."""
    out = df.copy()
    S, K, r, F = (out[c].to_numpy(float) for c in ("spot", "strike", "r", "forward"))
    T = out["dte"].to_numpy(float) / 365.0
    kind = out["type"].to_numpy(str)
    q = r - np.log(F / S) / T
    out["q"] = q
    for col, px in (("iv_bid", "bid"), ("iv_ask", "ask"), ("iv", "mid")):
        out[col] = iv_european(out[px].to_numpy(float), S, K, T, r, q, kind, tol=1e-10)
    vals = {g: np.full(len(out), np.nan) for g in GREEKS}
    for k in ("call", "put"):
        m = (kind == k) & out["iv"].notna().to_numpy()
        g = bs_greeks(S[m], K[m], T[m], r[m], out["iv"].to_numpy()[m], q[m], k)
        for name in GREEKS:
            vals[name][m] = g[name]
    return out.assign(**vals)


def _year(args: tuple[str, int]) -> int:
    folder, y = args
    con = duckdb.connect()
    con.execute("set threads = 1; set memory_limit = '2GB'")
    df = con.sql(f"""
        select c.d, c.expiration, c.dte, c.strike, c.type, c.bid, c.ask, c.mid, c.spot, f.r, f.forward
        from read_parquet('{folder}/chains/y={y}/*.parquet') c
        join read_parquet('{folder}/fwd.parquet') f using (d, expiration)
        where c.motivos = 0 and c.dte >= 1""").df()
    out = add_iv_greeks(df).drop(columns=["bid", "ask", "mid"])
    con.register("o", out)
    (Path(folder) / "iv").mkdir(exist_ok=True)
    con.execute("copy (select * replace (d::date as d, expiration::date as expiration) from o "
                f"order by d, expiration, type, strike) to '{folder}/iv/{y}.parquet' "
                "(format parquet, compression zstd)")
    return len(out)


def build_iv(folder: Path, years, workers: int = 4) -> int:
    """Un parquet por año en `folder/iv`. Se une a `chains` por (d, expiration, type, strike)."""
    with ProcessPoolExecutor(workers) as ex:
        return sum(ex.map(_year, [(str(folder), int(y)) for y in sorted(years, reverse=True)]))


def call_one_dividend(S, K, T, r, sigma, D, t_ex, n: int = 1201) -> tuple[np.ndarray, np.ndarray]:
    """Call (europea, americana) con UN dividendo discreto D en t_ex <= T. Vectorizada.

    Una call solo se ejerce antes de vencer justo antes de la fecha ex-dividendo, así que
    americana = e^{-r t} E[max(BS(S_t - D, T - t), S_t - K)], una integral en una dimensión (el caso de
    Roll, Geske y Whaley). Se integra con la regla del trapecio en z a ±8 desviaciones.
    """
    S, K, T, r, sigma, D, t_ex = np.broadcast_arrays(*(np.atleast_1d(np.asarray(v, float))
                                                       for v in (S, K, T, r, sigma, D, t_ex)))
    z = np.linspace(-8, 8, n)
    w = np.exp(-0.5 * z**2) / np.sqrt(2 * np.pi) * (z[1] - z[0])
    S, K, T, r, sigma, D, t = (v[:, None] for v in (S, K, T, r, sigma, D, t_ex))
    St = S * np.exp((r - 0.5 * sigma**2) * t + sigma * np.sqrt(t) * z)
    hold = bs_price(np.maximum(St - D, 1e-8), K, np.maximum(T - t, 1e-8), r, sigma, 0.0, "call")
    df = np.exp(-r * t)[:, 0]
    return df * (hold @ w), df * (np.maximum(hold, St - K) @ w)
