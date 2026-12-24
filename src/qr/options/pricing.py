"""Pricing de opciones vanilla: Black-Scholes analítico, EDP por diferencias finitas,
árbol binomial y Monte Carlo (RESEARCH_LOG [024], fase 1).

Convenciones
------------
- ``S`` spot, ``K`` strike, ``T`` años hasta vencimiento, ``r`` tipo continuo,
  ``sigma`` volatilidad anual, ``q`` rentabilidad por dividendo continua.
- ``kind`` es ``"call"`` o ``"put"``.
- Theta se da por año (dV/dt con t el tiempo de calendario, no τ = T - t), vega y rho
  por unidad (1,0 = 100 puntos de vol o de tipo), no por punto porcentual.

EDP
---
Con x = ln S y τ = T - t, la ecuación de Black-Scholes

    V_t + ½σ²S²V_SS + (r - q)S V_S - rV = 0

pasa a tener coeficientes constantes:

    V_τ = a V_xx + b V_x - r V,    a = ½σ², b = r - q - ½σ².

Es una ecuación de convección-difusión-reacción lineal; con el cambio
V = e^{αx + βτ} u se elimina el término de convección y la reacción y queda la ecuación
del calor u_τ = a u_xx. Por eso se discretiza en x y no en S: la malla uniforme en x es
geométrica en S, los coeficientes no dependen del nodo y el análisis de von Neumann es el
mismo que el de la ecuación del calor (λ = σ²Δτ/Δx²).

Esquema θ en τ (θ = 0 explícito, 1 implícito, ½ Crank-Nicolson) y diferencias centradas
de 2.º orden en x. Contorno Dirichlet con las asíntotas de la europea (o el valor
intrínseco en la americana). La malla se centra en ln S para que el spot sea un nodo y no
haga falta interpolar; el strike en general no cae en un nodo (véase el notebook).

Americana: en cada paso se resuelve el problema de complementariedad lineal
A V ≥ rhs, V ≥ g, (A V - rhs)·(V - g) = 0 con penalización (Forsyth y Vetzal 2002,
por defecto, vectorizado) o con PSOR (SOR proyectado, el de los cursos de CFD).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from math import exp, log, pi, sqrt

import numpy as np
from scipy.linalg import solve_banded
from scipy.special import ndtr

__all__ = [
    "FDResult",
    "binomial_price",
    "bs_greeks",
    "bs_price",
    "explicit_lambda",
    "fd_price",
    "mc_price",
]

SCHEMES = {"explicit": 0.0, "implicit": 1.0, "cn": 0.5}


def _check_kind(kind: str) -> None:
    if kind not in ("call", "put"):
        raise ValueError(f"kind debe ser 'call' o 'put', no {kind!r}")


def _payoff(S: np.ndarray | float, K: float, kind: str):
    return np.maximum(S - K, 0.0) if kind == "call" else np.maximum(K - S, 0.0)


# ---------------------------------------------------------------------------
# Black-Scholes analítico
# ---------------------------------------------------------------------------
def _d1d2(S, K, T, r, sigma, q):
    vs = sigma * np.sqrt(T)
    d1 = (np.log(S / K) + (r - q + 0.5 * sigma**2) * T) / vs
    return d1, d1 - vs


def bs_price(S, K, T, r, sigma, q=0.0, kind="call"):
    """Precio europeo de Black-Scholes-Merton. Acepta arrays (broadcast de numpy)."""
    _check_kind(kind)
    S, K, T = np.asarray(S, float), np.asarray(K, float), np.asarray(T, float)
    d1, d2 = _d1d2(S, K, T, r, sigma, q)
    dfq, dfr = np.exp(-q * T), np.exp(-r * T)
    if kind == "call":
        out = S * dfq * ndtr(d1) - K * dfr * ndtr(d2)
    else:
        out = K * dfr * ndtr(-d2) - S * dfq * ndtr(-d1)
    return out[()] if out.ndim == 0 else out


def _pdf(x):
    return np.exp(-0.5 * x**2) / sqrt(2 * pi)


def bs_greeks(S, K, T, r, sigma, q=0.0, kind="call") -> dict:
    """Delta, gamma, vega, theta (por año, dV/dt) y rho analíticas."""
    _check_kind(kind)
    S, K, T = np.asarray(S, float), np.asarray(K, float), np.asarray(T, float)
    d1, d2 = _d1d2(S, K, T, r, sigma, q)
    dfq, dfr = np.exp(-q * T), np.exp(-r * T)
    gamma = dfq * _pdf(d1) / (S * sigma * np.sqrt(T))
    vega = S * dfq * _pdf(d1) * np.sqrt(T)
    common = -S * dfq * _pdf(d1) * sigma / (2 * np.sqrt(T))
    if kind == "call":
        delta = dfq * ndtr(d1)
        theta = common + q * S * dfq * ndtr(d1) - r * K * dfr * ndtr(d2)
        rho = K * T * dfr * ndtr(d2)
    else:
        delta = -dfq * ndtr(-d1)
        theta = common - q * S * dfq * ndtr(-d1) + r * K * dfr * ndtr(-d2)
        rho = -K * T * dfr * ndtr(-d2)
    out = {"delta": delta, "gamma": gamma, "vega": vega, "theta": theta, "rho": rho}
    return {k: (v[()] if np.ndim(v) == 0 else v) for k, v in out.items()}


# ---------------------------------------------------------------------------
# Diferencias finitas
# ---------------------------------------------------------------------------
@dataclass
class FDResult:
    price: float
    delta: float
    gamma: float
    S: np.ndarray = field(repr=False)  # malla en S
    V: np.ndarray = field(repr=False)  # valor en τ = T
    dx: float = 0.0
    dt: float = 0.0
    lam: float = 0.0  # σ²Δτ/Δx², número de von Neumann
    iterations: int = 0  # iteraciones totales PSOR/penalización (americana)


def explicit_lambda(sigma: float, dt: float, dx: float) -> float:
    """λ = σ²Δτ/Δx². El explícito es estable (von Neumann) si λ ≲ 1."""
    return sigma**2 * dt / dx**2


def _cell_average_payoff(x: np.ndarray, dx: float, K: float, kind: str) -> np.ndarray:
    """Media exacta del payoff en la celda [x - Δx/2, x + Δx/2] (en x = ln S).

    Suaviza la discontinuidad de la derivada en el strike cuando este no cae en un nodo
    (Pooley, Vetzal y Forsyth 2003). Sin ello el error al refinar no es monótono.
    """
    lo, hi, k = x - dx / 2, x + dx / 2, log(K)
    if kind == "call":
        a = np.clip(k, lo, hi)  # tramo [a, hi] con S > K
        integral = (np.exp(hi) - np.exp(a)) - K * (hi - a)
    else:
        b = np.clip(k, lo, hi)  # tramo [lo, b] con S < K
        integral = K * (b - lo) - (np.exp(b) - np.exp(lo))
    return integral / dx


def _boundaries(S_lo, S_hi, K, tau, r, q, kind, american):
    """Valores Dirichlet en los extremos de la malla para un τ dado."""
    if kind == "call":
        lo = 0.0
        hi = S_hi * exp(-q * tau) - K * exp(-r * tau)
        if american:
            hi = max(hi, S_hi - K)
    else:
        lo = K * exp(-r * tau) - S_lo * exp(-q * tau)
        hi = 0.0
        if american:
            lo = max(lo, K - S_lo)
    return lo, hi


def _psor(diag, low, up, rhs, g, x0, omega, tol, max_iter):
    """SOR proyectado para la matriz tridiagonal (low, diag, up) con V ≥ g."""
    x = x0.copy()
    n = len(x)
    for it in range(1, max_iter + 1):
        err = 0.0
        for i in range(n):
            s = rhs[i]
            if i > 0:
                s -= low[i] * x[i - 1]
            if i < n - 1:
                s -= up[i] * x[i + 1]
            new = x[i] + omega * (s / diag[i] - x[i])
            new = max(g[i], new)
            err = max(err, abs(new - x[i]))
            x[i] = new
        if err < tol:
            return x, it
    raise RuntimeError(f"PSOR no converge en {max_iter} iteraciones (err={err:.2e})")


def _penalty(ab, rhs, g, x0, tol, max_iter, rho=1e8):
    """Penalización: resuelve (A + P) V = rhs + P g con P = ρ·1[V<g], iterando P.

    Para en cuanto el conjunto activo no cambia (la solución ya es la del sistema lineal
    con ese P) o el cambio relativo es < max(tol, 10/ρ): por debajo de 1/ρ el conjunto
    activo puede ciclar entre dos nodos de la frontera sin que la solución cambie.
    """
    x = x0.copy()
    stop = max(tol, 10.0 / rho)
    active = None
    for it in range(1, max_iter + 1):
        new_active = x < g
        if active is not None and np.array_equal(new_active, active):
            return x, it - 1
        active = new_active
        pen = np.where(active, rho, 0.0)
        abp = ab.copy()
        abp[1] += pen
        new = solve_banded((1, 1), abp, rhs + pen * g)
        if np.max(np.abs(new - x) / np.maximum(1.0, np.abs(new))) < stop:
            return new, it
        x = new
    raise RuntimeError(f"penalización no converge en {max_iter} iteraciones")


def fd_price(
    S: float,
    K: float,
    T: float,
    r: float,
    sigma: float,
    q: float = 0.0,
    kind: str = "call",
    scheme: str = "cn",
    n_x: int = 400,
    n_t: int = 400,
    n_sd: float = 5.0,
    rannacher: int = 0,
    smooth_payoff: bool = True,
    american: bool = False,
    lcp: str = "penalty",
    omega: float = 1.2,
    tol: float = 1e-8,
    max_iter: int = 10_000,
) -> FDResult:
    """Precio por diferencias finitas de la EDP de Black-Scholes en x = ln S.

    n_x: número de intervalos en x (par; el spot queda en el nodo central).
    n_t: número de pasos de tiempo.
    n_sd: semiancho de la malla en desviaciones típicas σ√T, ampliado si hace falta para
        que el strike quede dentro con el mismo margen.
    rannacher: número de pasos iniciales sustituidos por 2 medios pasos implícitos cada uno
        (solo tiene efecto con scheme="cn").
    smooth_payoff: condición inicial = media del payoff en cada celda en vez del valor
        nodal. La restricción de ejercicio de la americana usa siempre el payoff nodal.
    american: ejercicio anticipado; lcp = "penalty" o "psor".
    """
    _check_kind(kind)
    if scheme not in SCHEMES:
        raise ValueError(f"scheme debe ser uno de {list(SCHEMES)}")
    if n_x % 2:
        raise ValueError("n_x debe ser par para que el spot sea un nodo")
    a, b = 0.5 * sigma**2, r - q - 0.5 * sigma**2
    x0 = log(S)
    half = n_sd * sigma * sqrt(T) + abs(log(K / S))
    dx = 2 * half / n_x
    x = x0 + dx * np.arange(-n_x // 2, n_x // 2 + 1)
    Sg = np.exp(x)
    dt = T / n_t
    g = _payoff(Sg, K, kind)
    V = _cell_average_payoff(x, dx, K, kind) if smooth_payoff else g.copy()

    # Operador L V_i = l V_{i-1} + c V_i + u V_{i+1}
    l_ = a / dx**2 - b / (2 * dx)
    c_ = -2 * a / dx**2 - r
    u_ = a / dx**2 + b / (2 * dx)
    m = n_x - 1  # nodos interiores

    theta0 = SCHEMES[scheme]
    steps: list[tuple[float, float]] = []  # (θ, Δτ)
    n_ran = min(rannacher, n_t) if scheme == "cn" else 0
    steps += [(1.0, dt / 2)] * (2 * n_ran)
    steps += [(theta0, dt)] * (n_t - n_ran)

    tau = 0.0
    total_it = 0
    ab_cache: dict[tuple[float, float], np.ndarray] = {}
    for th, h in steps:
        tau_new = tau + h
        lo_new, hi_new = _boundaries(Sg[0], Sg[-1], K, tau_new, r, q, kind, american)
        Vi = V[1:-1]
        LV = l_ * V[:-2] + c_ * Vi + u_ * V[2:]
        rhs = Vi + (1 - th) * h * LV
        if th == 0.0 and not american:
            Vn = rhs
        else:
            rhs = rhs.copy()
            rhs[0] += th * h * l_ * lo_new
            rhs[-1] += th * h * u_ * hi_new
            key = (th, h)
            if key not in ab_cache:
                ab = np.zeros((3, m))
                ab[0, 1:] = -th * h * u_
                ab[1, :] = 1 - th * h * c_
                ab[2, :-1] = -th * h * l_
                ab_cache[key] = ab
            ab = ab_cache[key]
            gi = g[1:-1]
            if not american:
                Vn = solve_banded((1, 1), ab, rhs)
            elif th == 0.0:
                Vn = np.maximum(rhs, gi)
            elif lcp == "penalty":
                Vn, it = _penalty(ab, rhs, gi, np.maximum(Vi, gi), tol, max_iter)
                total_it += it
            elif lcp == "psor":
                diag = ab[1].copy()
                low = np.r_[0.0, ab[2, :-1]]
                up = np.r_[ab[0, 1:], 0.0]
                Vn, it = _psor(diag, low, up, rhs, gi, np.maximum(Vi, gi), omega, tol, max_iter)
                total_it += it
            else:
                raise ValueError("lcp debe ser 'penalty' o 'psor'")
        V = np.r_[lo_new, Vn, hi_new]
        tau = tau_new

    j = n_x // 2
    Vx = (V[j + 1] - V[j - 1]) / (2 * dx)
    Vxx = (V[j + 1] - 2 * V[j] + V[j - 1]) / dx**2
    return FDResult(
        price=float(V[j]),
        delta=float(Vx / S),
        gamma=float((Vxx - Vx) / S**2),
        S=Sg,
        V=V,
        dx=dx,
        dt=dt,
        lam=explicit_lambda(sigma, dt, dx),
        iterations=total_it,
    )


# ---------------------------------------------------------------------------
# Árbol binomial (Cox-Ross-Rubinstein)
# ---------------------------------------------------------------------------
def binomial_price(S, K, T, r, sigma, q=0.0, kind="call", n=1000, american=False) -> float:
    """Árbol CRR con n pasos. Error O(1/n) que oscila con la paridad de n."""
    _check_kind(kind)
    dt = T / n
    u = exp(sigma * sqrt(dt))
    d = 1 / u
    p = (exp((r - q) * dt) - d) / (u - d)
    if not 0 < p < 1:
        raise ValueError("probabilidad neutral al riesgo fuera de (0,1): aumenta n")
    disc = exp(-r * dt)
    j = np.arange(n + 1)
    ST = S * u ** (n - 2 * j)  # j bajadas
    V = _payoff(ST, K, kind)
    for step in range(n - 1, -1, -1):
        V = disc * (p * V[:-1] + (1 - p) * V[1:])
        if american:
            Sk = S * u ** (step - 2 * np.arange(step + 1))
            V = np.maximum(V, _payoff(Sk, K, kind))
    return float(V[0])


# ---------------------------------------------------------------------------
# Monte Carlo
# ---------------------------------------------------------------------------
def mc_price(
    S, K, T, r, sigma, q=0.0, kind="call", n_paths=100_000, antithetic=True, seed=None
) -> tuple[float, float]:
    """Europea por Monte Carlo con la solución exacta de la GBM en T.

    Devuelve (precio, error estándar). Con antitéticas el error estándar se calcula sobre
    las medias de cada par, que son independientes entre sí.
    """
    _check_kind(kind)
    rng = np.random.default_rng(seed)
    drift = (r - q - 0.5 * sigma**2) * T
    vol = sigma * sqrt(T)
    disc = exp(-r * T)
    if antithetic:
        z = rng.standard_normal(n_paths // 2)
        y = 0.5 * (
            _payoff(S * np.exp(drift + vol * z), K, kind)
            + _payoff(S * np.exp(drift - vol * z), K, kind)
        )
    else:
        z = rng.standard_normal(n_paths)
        y = _payoff(S * np.exp(drift + vol * z), K, kind)
    y = disc * y
    return float(y.mean()), float(y.std(ddof=1) / sqrt(len(y)))

