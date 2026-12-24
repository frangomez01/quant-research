"""Volatilidad implícita (RESEARCH_LOG [025], fase 2).

- ``iv_european``: vectorizada, Newton con salvaguarda de bisección. Cada opción mantiene
  un intervalo [lo, hi] que contiene la raíz (el precio BS es creciente en σ, vega > 0); si
  el paso de Newton sale del intervalo o la vega es casi nula, se bisecta. Converge
  cuadráticamente cerca de la raíz y nunca diverge.
- ``iv_american``: escalar, Brent sobre la EDP americana de [024]. Lenta (~15 ms por
  evaluación): para comprobar, no para cadenas enteras.
- ``iv_deamericanized``: resta la prima de ejercicio anticipado (EEP) calculada con la EDP
  en la IV europea del propio precio y vuelve a invertir BS. Una iteración basta cuando la
  EEP es pequeña (OTM); en ITM profundas se usa la exacta.

Precios fuera de las cotas de no arbitraje → NaN (un bid de 0 o por debajo del valor
intrínseco descontado no tiene IV). Bid y ask se invierten por separado: la IV del "mid"
no es un precio al que se pueda operar.
"""
from __future__ import annotations

import numpy as np
from scipy.optimize import brentq
from scipy.special import ndtr

from qr.options.pricing import bs_price, fd_price

SIGMA_LO, SIGMA_HI = 1e-4, 5.0


def no_arb_bounds(S, K, T, r, q=0.0, kind="call", american=False):
    """Cotas (inferior, superior) del precio de una opción."""
    S, K, T = (np.asarray(v, float) for v in (S, K, T))
    fs, fk = S * np.exp(-q * T), K * np.exp(-r * T)
    if kind == "call":
        lo, hi = np.maximum(fs - fk, 0.0), fs
        if american:
            lo, hi = np.maximum(lo, S - K), S
    else:
        lo, hi = np.maximum(fk - fs, 0.0), fk
        if american:
            lo, hi = np.maximum(lo, K - S), K
    return lo, hi


def _vega(S, K, T, r, sigma, q):
    vs = sigma * np.sqrt(T)
    d1 = (np.log(S / K) + (r - q + 0.5 * sigma**2) * T) / vs
    return S * np.exp(-q * T) * np.exp(-0.5 * d1**2) / np.sqrt(2 * np.pi) * np.sqrt(T)


def iv_european(price, S, K, T, r, q=0.0, kind="call", tol=1e-12, max_iter=100, min_time_value=1e-6):
    """IV europea vectorizada, también en ``r`` y ``q``. ``kind`` puede ser un str o un array de 'call'/'put'.

    Si el valor temporal (precio - cota inferior) es < min_time_value, la IV no es
    identificable (cualquier σ pequeña da el mismo precio hasta el redondeo): NaN.
    """
    price, S, K, T, r, q = np.broadcast_arrays(*(np.asarray(v, float) for v in (price, S, K, T, r, q)))
    kinds = np.broadcast_to(np.asarray(kind), price.shape)
    is_call = kinds == "call"
    out = np.full(price.shape, np.nan)

    lo_c, hi_c = no_arb_bounds(S, K, T, r, q, "call")
    lo_p, hi_p = no_arb_bounds(S, K, T, r, q, "put")
    lo_b = np.where(is_call, lo_c, lo_p)
    hi_b = np.where(is_call, hi_c, hi_p)
    ok = np.isfinite(price) & (price - lo_b > min_time_value) & (price < hi_b) & (T > 0)
    if not ok.any():
        return out[()] if out.ndim == 0 else out

    p, s_, k_, t_, c_ = price[ok], S[ok], K[ok], T[ok], is_call[ok]
    r, q = r[ok], q[ok]

    def f(sig, i):
        call = bs_price(s_[i], k_[i], t_[i], r[i], sig, q[i], "call")
        # paridad put-call para no evaluar dos veces
        put = call - s_[i] * np.exp(-q[i] * t_[i]) + k_[i] * np.exp(-r[i] * t_[i])
        return np.where(c_[i], call, put) - p[i]

    lo = np.full(p.shape, SIGMA_LO)
    hi = np.full(p.shape, SIGMA_HI)
    # arranque de Brenner-Subrahmanyam (ATM), recortado al intervalo
    sig = np.clip(np.sqrt(2 * np.pi / t_) * p / s_, 0.05, 2.0)
    todo = np.arange(p.size)  # solo se itera sobre lo que falta por converger
    for _ in range(max_iter):
        x = sig[todo]
        err = f(x, todo)
        keep = np.abs(err) >= tol * np.maximum(1.0, p[todo])
        todo, x, err = todo[keep], x[keep], err[keep]
        if not todo.size:
            break
        hi[todo] = np.where(err > 0, x, hi[todo])
        lo[todo] = np.where(err < 0, x, lo[todo])
        v = _vega(s_[todo], k_[todo], t_[todo], r[todo], x, q[todo])
        with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
            newton = x - err / v
        a, b = lo[todo], hi[todo]
        bad = ~np.isfinite(newton) | (newton <= a) | (newton >= b)
        new = np.where(bad, 0.5 * (a + b), newton)
        moved = np.abs(new - x) >= 1e-14
        sig[todo[moved]] = new[moved]
        todo = todo[moved]
    sig[todo] = np.nan
    out[ok] = sig
    return out[()] if out.ndim == 0 else out


def iv_american(price, S, K, T, r, q=0.0, kind="put", n_x=200, n_t=100, xtol=1e-6):
    """IV americana exacta por Brent sobre la EDP (CN + Rannacher + penalización)."""
    lo_b, hi_b = no_arb_bounds(S, K, T, r, q, kind, american=True)
    if not (np.isfinite(price) and lo_b < price < hi_b):
        return np.nan

    def f(sig):
        return fd_price(S, K, T, r, sig, q, kind, american=True, n_x=n_x, n_t=n_t, rannacher=2).price - price

    a, b = 0.01, 3.0
    fa, fb = f(a), f(b)
    if fa > 0 or fb < 0:
        return np.nan
    return float(brentq(f, a, b, xtol=xtol))


def early_exercise_premium(S, K, T, r, sigma, q=0.0, kind="put", n_x=200, n_t=100) -> float:
    """EEP = americana(EDP) - europea(analítica) con la misma σ.

    Se calcula la europea también con la EDP y misma malla para que el error de
    discretización se cancele en la resta.
    """
    kw = {"n_x": n_x, "n_t": n_t, "rannacher": 2}
    am = fd_price(S, K, T, r, sigma, q, kind, american=True, **kw).price
    eu = fd_price(S, K, T, r, sigma, q, kind, american=False, **kw).price
    return max(am - eu, 0.0)


def iv_deamericanized(price, S, K, T, r, q=0.0, kind="put", n_x=200, n_t=100):
    """IV de una americana restando la EEP (calculada en la IV europea del precio)."""
    scalar = all(np.ndim(v) == 0 for v in (price, S, K, T))
    price, S, K, T = np.broadcast_arrays(*(np.asarray(v, float) for v in (price, S, K, T)))
    kinds = np.broadcast_to(np.asarray(kind), price.shape)
    iv0 = np.atleast_1d(iv_european(price, S, K, T, r, q, kinds))
    price, S, K, T, kinds = (np.atleast_1d(v) for v in (price, S, K, T, kinds))
    eep = np.zeros(price.shape)
    for idx in zip(*np.nonzero(np.isfinite(iv0)), strict=True):
        eep[idx] = early_exercise_premium(S[idx], K[idx], T[idx], r, iv0[idx], q, str(kinds[idx]), n_x, n_t)
    iv = iv_european(price - eep, S, K, T, r, q, kinds)
    if iv.size == 1 and scalar:
        return float(iv[0]), float(eep[0])
    return iv, eep


def bs_delta(S, K, T, r, sigma, q=0.0, kind="call"):
    """Delta BS vectorizada (útil para elegir strikes por delta)."""
    vs = sigma * np.sqrt(T)
    d1 = (np.log(S / K) + (r - q + 0.5 * sigma**2) * T) / vs
    dc = np.exp(-q * T) * ndtr(d1)
    return np.where(np.asarray(kind) == "call", dc, dc - np.exp(-q * T))
