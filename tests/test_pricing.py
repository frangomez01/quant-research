"""Tests de qr.options.pricing contra la solución analítica de Black-Scholes ([024])."""
import numpy as np
import pytest

from qr.options.pricing import (
    binomial_price,
    bs_greeks,
    bs_price,
    explicit_lambda,
    fd_price,
    mc_price,
)

P = {"S": 100.0, "K": 100.0, "T": 1.0, "r": 0.05, "sigma": 0.2, "q": 0.0}
PQ = {"S": 100.0, "K": 110.0, "T": 0.5, "r": 0.03, "sigma": 0.3, "q": 0.02}
LS = {"S": 36.0, "K": 40.0, "T": 1.0, "r": 0.06, "sigma": 0.2}


def test_bs_reference_value():
    # Hull: call ATM S=K=100, r=5%, σ=20%, T=1 → 10,4506
    assert bs_price(**P) == pytest.approx(10.450583572185565, abs=1e-10)


@pytest.mark.parametrize("p", [P, PQ])
def test_put_call_parity(p):
    c, put = bs_price(**p, kind="call"), bs_price(**p, kind="put")
    fwd = p["S"] * np.exp(-p["q"] * p["T"]) - p["K"] * np.exp(-p["r"] * p["T"])
    assert c - put == pytest.approx(fwd, abs=1e-12)


@pytest.mark.parametrize("kind", ["call", "put"])
@pytest.mark.parametrize("p", [P, PQ])
def test_greeks_match_finite_differences(p, kind):
    g = bs_greeks(**p, kind=kind)
    f = lambda **kw: bs_price(**{**p, **kw}, kind=kind)
    h = 1e-3
    S, T, r, s = p["S"], p["T"], p["r"], p["sigma"]
    assert g["delta"] == pytest.approx((f(S=S + h) - f(S=S - h)) / (2 * h), abs=1e-7)
    assert g["gamma"] == pytest.approx((f(S=S + h) - 2 * f() + f(S=S - h)) / h**2, abs=1e-5)
    assert g["vega"] == pytest.approx((f(sigma=s + h) - f(sigma=s - h)) / (2 * h), rel=1e-5)
    assert g["rho"] == pytest.approx((f(r=r + h) - f(r=r - h)) / (2 * h), rel=1e-5)
    # theta = dV/dt = -dV/dT
    assert g["theta"] == pytest.approx(-(f(T=T + h) - f(T=T - h)) / (2 * h), rel=1e-5)


def test_bs_vectorised():
    S = np.array([80.0, 100.0, 120.0])
    out = bs_price(S, 100, 1, 0.05, 0.2)
    assert out.shape == (3,)
    assert np.all(np.diff(out) > 0)


@pytest.mark.parametrize("scheme,n_t", [("explicit", 2000), ("implicit", 2000), ("cn", 400)])
@pytest.mark.parametrize("kind", ["call", "put"])
@pytest.mark.parametrize("p", [P, PQ])
def test_fd_matches_analytic(p, kind, scheme, n_t):
    exact = bs_price(**p, kind=kind)
    res = fd_price(**p, kind=kind, scheme=scheme, n_x=400, n_t=n_t, rannacher=2)
    assert res.price == pytest.approx(exact, abs=5e-3)
    g = bs_greeks(**p, kind=kind)
    assert res.delta == pytest.approx(g["delta"], abs=1e-3)
    assert res.gamma == pytest.approx(g["gamma"], abs=1e-3)


def _errors(scheme, n_list, n_t_fn, **kw):
    exact = bs_price(**PQ)
    return [abs(fd_price(**PQ, scheme=scheme, n_x=n, n_t=n_t_fn(n), **kw).price - exact) for n in n_list]


def test_cn_second_order():
    e = _errors("cn", [100, 200, 400], lambda n: n, rannacher=2)
    orders = np.log2(np.array(e[:-1]) / np.array(e[1:]))
    assert np.all(orders > 1.8)


def test_implicit_first_order_in_time():
    e = _errors("implicit", [200, 400, 800], lambda n: n)
    orders = np.log2(np.array(e[:-1]) / np.array(e[1:]))
    assert np.all((orders > 0.7) & (orders < 1.3))


def test_explicit_von_neumann_limit():
    dx = fd_price(**P, scheme="implicit", n_x=200, n_t=1).dx
    exact = bs_price(**P)
    for lam, stable in [(0.9, True), (1.2, False)]:
        n_t = int(np.ceil(P["sigma"] ** 2 * P["T"] / (lam * dx**2)))
        assert explicit_lambda(P["sigma"], P["T"] / n_t, dx) == pytest.approx(lam, rel=0.01)
        with np.errstate(over="ignore", invalid="ignore"):
            err = abs(fd_price(**P, scheme="explicit", n_x=200, n_t=n_t).price - exact)
        assert (err < 0.01) if stable else not (err < 1.0)


def test_implicit_stable_with_huge_timestep():
    # λ = 160: el explícito explotaría; el implícito es estable pero con error O(Δt)
    exact = bs_price(**P)
    e10 = fd_price(**P, scheme="implicit", n_x=400, n_t=10)
    e20 = fd_price(**P, scheme="implicit", n_x=400, n_t=20)
    assert e10.lam > 100
    assert abs(e10.price - exact) < 0.15
    assert abs(e20.price - exact) == pytest.approx(abs(e10.price - exact) / 2, rel=0.1)


def test_cn_gamma_oscillates_without_rannacher():
    kw = dict(**{**P, "T": 0.25}, n_x=800, n_t=20, smooth_payoff=False)
    exact_gamma = bs_greeks(**{**P, "T": 0.25})["gamma"]

    def gamma_grid(res):
        V, dx, S = res.V, res.dx, res.S
        Vx = (V[2:] - V[:-2]) / (2 * dx)
        Vxx = (V[2:] - 2 * V[1:-1] + V[:-2]) / dx**2
        return (Vxx - Vx) / S[1:-1] ** 2

    raw = fd_price(**kw, scheme="cn", rannacher=0)
    ran = fd_price(**kw, scheme="cn", rannacher=2)
    assert gamma_grid(raw).min() < 0  # gamma negativa en una call: oscilación espuria
    assert gamma_grid(ran).min() > -1e-6  # solo ruido de redondeo lejos del strike
    assert ran.gamma == pytest.approx(exact_gamma, abs=1e-4)


def test_smoothed_payoff_gives_monotone_convergence_off_node():
    p = {**P, "K": 105.0}
    exact = bs_price(**p)
    e = [abs(fd_price(**p, n_x=n, n_t=n, rannacher=2).price - exact) for n in (100, 200, 400, 800)]
    assert np.all(np.diff(e) < 0)


def test_binomial_converges():
    exact = bs_price(**P)
    assert binomial_price(**P, n=2000) == pytest.approx(exact, abs=2e-3)
    assert binomial_price(**PQ, kind="put", n=2000) == pytest.approx(bs_price(**PQ, kind="put"), abs=5e-3)


def test_mc_within_standard_error():
    exact = bs_price(**PQ, kind="put")
    price, se = mc_price(**PQ, kind="put", n_paths=200_000, seed=7)
    assert abs(price - exact) < 4 * se
    assert se < 0.02


def test_american_put_longstaff_schwartz():
    euro = bs_price(**LS, kind="put")
    fd = fd_price(**LS, kind="put", american=True, n_x=400, n_t=400, rannacher=2).price
    bi = binomial_price(**LS, kind="put", american=True, n=2000)
    assert fd > euro + 0.5  # prima de ejercicio anticipado
    assert fd == pytest.approx(4.4867, abs=2e-3)  # valor continuo (binomial n=10000: 4,48669)
    assert bi == pytest.approx(fd, abs=2e-3)


def test_psor_equals_penalty():
    kw = dict(**LS, kind="put", american=True, n_x=100, n_t=50, rannacher=2)
    pen = fd_price(**kw, lcp="penalty").price
    psor = fd_price(**kw, lcp="psor", omega=1.2).price
    assert psor == pytest.approx(pen, abs=1e-6)


def test_american_call_without_dividends_is_european():
    am = fd_price(**P, american=True, rannacher=2).price
    eu = fd_price(**P, rannacher=2).price
    assert am == pytest.approx(eu, abs=1e-10)


def test_american_call_with_dividends_has_premium():
    p = {**P, "q": 0.08}
    am = fd_price(**p, american=True, rannacher=2).price
    assert am > bs_price(**p) + 0.05


def test_input_validation():
    with pytest.raises(ValueError):
        bs_price(**P, kind="straddle")
    with pytest.raises(ValueError):
        fd_price(**P, n_x=101)
    with pytest.raises(ValueError):
        fd_price(**P, scheme="adi")
