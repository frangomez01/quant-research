"""Tests de la fase 2 de [038]: IV y griegas por lotes, Montecarlo a 3 errores estándar y call con dividendo."""
import numpy as np
import pandas as pd
import pytest

from qr.options.pricing import bs_greeks, bs_price, mc_price
from qr.options.spy_iv import add_iv_greeks, call_one_dividend

R, Q, SIG, S0, DTE = 0.03, 0.015, 0.2, 100.0, 35


def chain():
    T = DTE / 365
    rows = [(k, t, float(bs_price(S0, k, T, R, SIG, Q, t))) for k in np.arange(90.0, 111.0, 5) for t in ("call", "put")]
    df = pd.DataFrame(rows, columns=["strike", "type", "mid"])
    return df.assign(spot=S0, dte=DTE, r=R, forward=S0 * np.exp((R - Q) * T), bid=df["mid"] - 0.02, ask=df["mid"] + 0.02)


def test_recovers_sigma_q_and_greeks():
    out = add_iv_greeks(chain())
    np.testing.assert_allclose(out["q"], Q, atol=1e-12)
    np.testing.assert_allclose(out["iv"], SIG, atol=1e-7)
    assert (out["iv_bid"].dropna() < SIG).all() and (out["iv_ask"] > SIG).all()
    for _, x in out.iterrows():
        g = bs_greeks(S0, x["strike"], DTE / 365, R, SIG, Q, x["type"])
        for name in g:
            assert x[name] == pytest.approx(g[name], abs=1e-4)


def test_price_below_bound_gives_nan_not_a_number():
    df = chain()
    df.loc[0, ["bid", "mid", "ask"]] = [9.0, 9.1, 9.2]  # call 90 con intrínseco > 10
    out = add_iv_greeks(df)
    assert np.isnan(out.loc[0, "iv"]) and np.isnan(out.loc[0, "delta"])
    assert out["iv"].notna().sum() == len(df) - 1


@pytest.mark.parametrize("kind", ["call", "put"])
@pytest.mark.parametrize("K", [97.0, 100.0, 103.0])
def test_mc_within_three_standard_errors(kind, K):
    p = {"S": S0, "K": K, "T": DTE / 365, "r": R, "sigma": SIG, "q": Q, "kind": kind}
    price, se = mc_price(**p, n_paths=200_000, antithetic=True, seed=38)
    assert abs(price - bs_price(**p)) < 3 * se


def test_mc_standard_error_is_calibrated():
    # si el error estándar estuviera mal (p. ej. tratar los pares antitéticos como independientes), z no sería N(0,1)
    p = {"S": S0, "K": 103.0, "T": DTE / 365, "r": R, "sigma": SIG, "q": Q}
    exact = bs_price(**p)
    z = np.array([(v - exact) / se for v, se in (mc_price(**p, n_paths=20_000, seed=s) for s in range(400))])
    assert 0.9 < z.std() < 1.1
    assert np.mean(np.abs(z) < 3) > 0.985


def test_antithetic_reduces_error():
    p = {"S": S0, "K": 100.0, "T": DTE / 365, "r": R, "sigma": SIG, "q": Q}
    assert mc_price(**p, n_paths=100_000, antithetic=True, seed=1)[1] < mc_price(**p, n_paths=100_000, antithetic=False, seed=1)[1]


def test_call_one_dividend_limits():
    T = DTE / 365
    eu, am = call_one_dividend(S0, [90.0, 100.0, 110.0], T, R, SIG, 0.0, T / 2)
    np.testing.assert_allclose(eu, bs_price(S0, np.array([90.0, 100.0, 110.0]), T, R, SIG), atol=1e-6)
    np.testing.assert_allclose(am, eu, atol=1e-6)  # sin dividendo no compensa ejercer
    eu, am = call_one_dividend(S0, 80.0, T, R, 0.1, 1.5, T - 1 / 365)
    assert am[0] > eu[0] + 0.5  # muy dentro de dinero y a un día de vencer, se ejerce para cobrar el dividendo


def test_call_one_dividend_matches_binomial():
    # árbol CRR con caída D del subyacente en t_ex, interpolando en S
    S, K, T, r, s, D, n = 100.0, 97.0, 40 / 365, 0.04, 0.2, 1.5, 2000
    k_ex = n // 2
    dt = T / n
    u = np.exp(s * np.sqrt(dt))
    p, disc = (np.exp(r * dt) - 1 / u) / (u - 1 / u), np.exp(-r * dt)
    V = np.maximum(S * u ** (n - 2.0 * np.arange(n + 1)) - K, 0)
    for i in range(n - 1, -1, -1):
        V = disc * (p * V[:-1] + (1 - p) * V[1:])
        if i == k_ex:
            Sk = S * u ** (i - 2.0 * np.arange(i + 1))
            V = np.maximum(np.interp(Sk - D, Sk[::-1], V[::-1]), Sk - K)
    _, am = call_one_dividend(S, K, T, r, s, D, T / 2)
    assert am[0] == pytest.approx(V[0], abs=5e-3)
