"""[024] Black-Scholes como EDP: convergencia, estabilidad y comparación de métodos.

Todas las funciones devuelven DataFrames o dicts para que el notebook
`notebooks/e024_bs_convergence.ipynb` y el script `scripts/e024_bs_pde.py` las reutilicen.
"""
from __future__ import annotations

import json
from math import exp, sqrt
from pathlib import Path

import numpy as np
import pandas as pd

from qr.data.store import ROOT
from qr.options.pricing import (
    binomial_price,
    bs_greeks,
    bs_price,
    fd_price,
    mc_price,
)
from qr.validation.report import to_jsonable

# Caso base: call ATM a 1 año (Hull, ejemplo clásico)
BASE = {"S": 100.0, "K": 100.0, "T": 1.0, "r": 0.05, "sigma": 0.2, "q": 0.0}
# Put americana de Longstaff y Schwartz (2001), tabla 1, primera fila
LS = {"S": 36.0, "K": 40.0, "T": 1.0, "r": 0.06, "sigma": 0.2, "q": 0.0}
LS_TABLE = 4.478  # valor por EDP del artículo: ejercicio 50 veces al año, no continuo


def _order(err: pd.Series) -> pd.Series:
    """Orden observado entre refinamientos consecutivos de factor 2."""
    return np.log2(err.shift(1) / err)


def convergence(
    n_list=(50, 100, 200, 400, 800, 1600),
    K: float = 100.0,
    kind: str = "call",
    smooth_payoff: bool = True,
) -> pd.DataFrame:
    """Error frente a la analítica al refinar Δx y Δt a la vez.

    explícito: λ = σ²Δt/Δx² fijo en 0,4 (Δt ∝ Δx², por estabilidad).
    implícito y CN: Δt ∝ Δx (n_t = n_x), el refinamiento habitual con esquemas estables.
    """
    p = {**BASE, "K": K}
    exact = bs_price(**p, kind=kind)
    rows = []
    for n in n_list:
        probe = fd_price(**p, kind=kind, scheme="implicit", n_x=n, n_t=1)
        n_t_exp = int(np.ceil(p["sigma"] ** 2 * p["T"] / (0.4 * probe.dx**2)))
        cases = [
            ("explícito", "explicit", n_t_exp, 0),
            ("implícito", "implicit", n, 0),
            ("CN", "cn", n, 0),
            ("CN + Rannacher", "cn", n, 2),
        ]
        for label, scheme, n_t, ran in cases:
            res = fd_price(
                **p, kind=kind, scheme=scheme, n_x=n, n_t=n_t, rannacher=ran,
                smooth_payoff=smooth_payoff,
            )
            rows.append(
                {
                    "esquema": label,
                    "n_x": n,
                    "n_t": n_t,
                    "dx": res.dx,
                    "lam": res.lam,
                    "precio": res.price,
                    "error": abs(res.price - exact),
                }
            )
    df = pd.DataFrame(rows)
    df["orden"] = df.groupby("esquema")["error"].transform(_order)
    return df


def explicit_stability(n_x: int = 200, lams=(0.5, 0.9, 1.0, 1.05, 1.1, 1.5)) -> pd.DataFrame:
    """Error del explícito al cruzar el límite de von Neumann λ ≈ 1."""
    exact = bs_price(**BASE)
    dx = fd_price(**BASE, scheme="implicit", n_x=n_x, n_t=1).dx
    rows = []
    for lam in lams:
        n_t = int(np.ceil(BASE["sigma"] ** 2 * BASE["T"] / (lam * dx**2)))
        with np.errstate(over="ignore", invalid="ignore"):
            res = fd_price(**BASE, scheme="explicit", n_x=n_x, n_t=n_t)
        rows.append({"lam_objetivo": lam, "lam": res.lam, "n_t": n_t, "error": abs(res.price - exact)})
    return pd.DataFrame(rows)


def gamma_profile(
    n_x: int = 800, n_t: int = 20, T: float = 0.25, smooth_payoff: bool = False
) -> pd.DataFrame:
    """Gamma en la malla para CN con Δt grande (λ ≫ 1), con y sin Rannacher, frente a la
    analítica. Vencimiento corto para que el pico de gamma sea estrecho."""
    p = {**BASE, "T": T}
    out = {}
    for label, scheme, ran in [("CN", "cn", 0), ("CN + Rannacher", "cn", 2), ("implícito", "implicit", 0)]:
        res = fd_price(**p, scheme=scheme, n_x=n_x, n_t=n_t, rannacher=ran, smooth_payoff=smooth_payoff)
        dx = res.dx
        V = res.V
        Vx = (V[2:] - V[:-2]) / (2 * dx)
        Vxx = (V[2:] - 2 * V[1:-1] + V[:-2]) / dx**2
        S = res.S[1:-1]
        out[label] = (Vxx - Vx) / S**2
        out["S"] = S
        out["lam"] = res.lam
    df = pd.DataFrame({k: v for k, v in out.items() if k != "lam"})
    df["analítica"] = bs_greeks(df["S"].to_numpy(), **{k: v for k, v in p.items() if k != "S"})["gamma"]
    df.attrs["lam"] = out["lam"]
    return df[(df["S"] > 80) & (df["S"] < 125)].reset_index(drop=True)


def binomial_convergence(n_list=range(10, 401, 1)) -> pd.DataFrame:
    exact = bs_price(**BASE)
    return pd.DataFrame(
        [{"n": n, "error": binomial_price(**BASE, n=n) - exact} for n in n_list]
    )


def mc_convergence(paths=(1_000, 4_000, 16_000, 64_000, 256_000, 1_024_000), seed=24) -> pd.DataFrame:
    exact = bs_price(**BASE)
    rows = []
    for m in paths:
        for anti in (False, True):
            price, se = mc_price(**BASE, n_paths=m, antithetic=anti, seed=seed)
            rows.append({"caminos": m, "antitéticas": anti, "precio": price, "se": se, "error": price - exact})
    return pd.DataFrame(rows)


def bermudan_binomial(S, K, T, r, sigma, q=0.0, n=5000, exercises_per_year=50) -> float:
    """Put bermudana en árbol CRR: ejercicio solo en las fechas t = k/exercises_per_year."""
    dt = T / n
    u = exp(sigma * sqrt(dt))
    d = 1 / u
    p = (exp((r - q) * dt) - d) / (u - d)
    disc = exp(-r * dt)
    ex_steps = {round(k / exercises_per_year / dt) for k in range(1, int(T * exercises_per_year) + 1)}
    V = np.maximum(K - S * u ** (n - 2 * np.arange(n + 1)), 0.0)
    for step in range(n - 1, -1, -1):
        V = disc * (p * V[:-1] + (1 - p) * V[1:])
        if step in ex_steps:
            V = np.maximum(V, K - S * u ** (step - 2 * np.arange(step + 1)))
    return float(V[0])


def american_benchmark() -> pd.DataFrame:
    euro = bs_price(**LS, kind="put")
    rows = [
        ("europea analítica", euro, None),
        ("binomial CRR n=10000", binomial_price(**LS, kind="put", american=True, n=10_000), None),
    ]
    for n in (200, 400, 800, 1600):
        r = fd_price(**LS, kind="put", american=True, n_x=n, n_t=n, rannacher=2)
        rows.append((f"EDP CN+Rannacher penalización {n}×{n}", r.price, r.iterations))
    r = fd_price(**LS, kind="put", american=True, n_x=200, n_t=200, rannacher=2, lcp="psor", omega=1.2)
    rows.append(("EDP CN+Rannacher PSOR 200×200", r.price, r.iterations))
    rows.append(("bermudana 50/año, binomial n=5000", bermudan_binomial(**LS), None))
    rows.append(("Longstaff-Schwartz tabla 1 (50/año)", LS_TABLE, None))
    return pd.DataFrame(rows, columns=["método", "precio", "iteraciones LCP"])


def exercise_boundary(n_x: int = 800, n_t: int = 400) -> pd.Series:
    """Frontera de ejercicio S*(τ) de la put americana LS: mayor S con V = payoff."""
    from qr.options.pricing import fd_price as _fd

    taus = np.linspace(LS["T"] / 20, LS["T"], 20)
    out = {}
    for tau in taus:
        r = _fd(**{**LS, "T": float(tau)}, kind="put", american=True, n_x=n_x, n_t=max(20, int(n_t * tau)), rannacher=2)
        g = np.maximum(LS["K"] - r.S, 0)
        ex = (r.V - g < 1e-6) & (g > 0)
        out[float(tau)] = float(r.S[ex].max()) if ex.any() else np.nan
    return pd.Series(out, name="S*")


def run(out_dir: Path | None = None) -> dict:
    out_dir = out_dir or ROOT / "reports"
    conv = convergence()
    conv_otm = convergence(K=105.0)
    conv_otm_raw = convergence(K=105.0, smooth_payoff=False)
    gam = gamma_profile()
    gam_s = gamma_profile(smooth_payoff=True)
    gerr = {
        f"{lab}{' (payoff suavizado)' if d is gam_s else ''}": float((d[lab] - d["analítica"]).abs().max())
        for d in (gam, gam_s)
        for lab in ("CN", "CN + Rannacher", "implícito")
    }
    binom = binomial_convergence(range(100, 106))
    mc = mc_convergence()
    stab = explicit_stability()
    amer = american_benchmark()
    euro_call_amer = fd_price(**BASE, american=True, rannacher=2).price
    euro_call = fd_price(**BASE, rannacher=2).price
    summary = {
        "caso_base": BASE,
        "analitica": bs_price(**BASE),
        "convergencia_K100": conv.to_dict(orient="records"),
        "convergencia_K105": conv_otm.to_dict(orient="records"),
        "convergencia_K105_sin_suavizar": conv_otm_raw.to_dict(orient="records"),
        "estabilidad_explicito": stab.to_dict(orient="records"),
        "gamma_lambda": gam.attrs["lam"],
        "gamma_error_max": gerr,
        "binomial_n100_105": binom.to_dict(orient="records"),
        "montecarlo": mc.to_dict(orient="records"),
        "americana_LS": amer.to_dict(orient="records"),
        "call_americana_menos_europea_sin_div": euro_call_amer - euro_call,
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "e024_bs_pde.json").write_text(json.dumps(to_jsonable(summary), indent=1, ensure_ascii=False))
    return summary


# ---------------------------------------------------------------------------
# Figuras
# ---------------------------------------------------------------------------
def make_figures(out_dir: Path | None = None) -> list[Path]:
    import matplotlib.pyplot as plt

    out_dir = out_dir or ROOT / "reports" / "figures"
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []

    # 1. Convergencia
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2), sharey=True)
    for ax, (title, df) in zip(
        axes,
        [
            ("K = 100 (strike en nodo), payoff suavizado", convergence()),
            ("K = 105, payoff nodal sin suavizar", convergence(K=105.0, smooth_payoff=False)),
        ],
        strict=True,
    ):
        for lab, g in df.groupby("esquema", sort=False):
            ax.loglog(g["dx"], g["error"], "o-", label=lab)
        dx = df["dx"].unique()
        ax.loglog(dx, 0.5 * dx**2 / dx[0] ** 2 * df["error"].max(), "k:", label="pendiente 2")
        ax.loglog(dx, dx / dx[0] * df["error"].max(), "k--", label="pendiente 1")
        ax.xaxis.set_minor_formatter(plt.NullFormatter())
        ax.set_xlabel("Δx (en ln S)")
        ax.set_title(title, fontsize=10)
        ax.grid(True, which="both", alpha=0.3)
    axes[0].set_ylabel("|error| frente a la analítica ($)")
    axes[0].legend(fontsize=8)
    fig.suptitle("[024] Convergencia: explícito con λ = 0,4; implícito y CN con Δt ∝ Δx")
    fig.tight_layout()
    paths.append(out_dir / "e024_convergence.png")
    fig.savefig(paths[-1], dpi=120)
    plt.close(fig)

    # 2. Estabilidad del explícito
    st = explicit_stability(lams=tuple(np.round(np.arange(0.5, 1.31, 0.05), 2)))
    fig, ax = plt.subplots(figsize=(6, 4))
    ax.semilogy(st["lam"], st["error"], "o-")
    ax.axvline(1.0, color="k", ls="--", lw=1)
    ax.set_xlabel("λ = σ²Δt/Δx²")
    ax.set_ylabel("|error| ($)")
    ax.set_title("[024] Explícito: límite de von Neumann λ ≈ 1 (n_x = 200)")
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    paths.append(out_dir / "e024_explicit_stability.png")
    fig.savefig(paths[-1], dpi=120)
    plt.close(fig)

    # 3. Gamma de CN con Δt grande
    g = gamma_profile()
    fig, ax = plt.subplots(figsize=(7, 4.2))
    ax.plot(g["S"], g["CN"], lw=1, label="CN (θ = ½)")
    ax.plot(g["S"], g["CN + Rannacher"], lw=2, label="CN + 2 pasos Rannacher")
    ax.plot(g["S"], g["analítica"], "k--", lw=1, label="analítica")
    ax.set_ylim(-0.1, 0.15)
    ax.set_xlabel("S")
    ax.set_ylabel("Γ")
    ax.set_title(f"[024] Gamma de una call a 3 meses con λ = {g.attrs['lam']:.0f} (20 pasos)")
    ax.legend(fontsize=8)
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    paths.append(out_dir / "e024_cn_gamma.png")
    fig.savefig(paths[-1], dpi=120)
    plt.close(fig)

    # 4. Binomial y Monte Carlo
    b = binomial_convergence(range(10, 401))
    mc = mc_convergence()
    fig, axes = plt.subplots(1, 2, figsize=(11, 4))
    axes[0].plot(b["n"], b["error"], lw=0.7)
    axes[0].plot(b["n"], 1.0 / b["n"], "k:", label="±1/n")
    axes[0].plot(b["n"], -1.0 / b["n"], "k:")
    axes[0].set_xlabel("pasos n")
    axes[0].set_ylabel("error ($)")
    axes[0].set_title("Binomial CRR: O(1/n) con oscilación par/impar", fontsize=10)
    axes[0].set_ylim(-0.05, 0.05)
    axes[0].legend(fontsize=8)
    for anti, gdf in mc.groupby("antitéticas"):
        lab = "antitéticas" if anti else "simple"
        axes[1].errorbar(gdf["caminos"], gdf["error"], yerr=2 * gdf["se"], fmt="o", capsize=3, label=f"{lab} (±2 EE)")
    axes[1].axhline(0, color="k", lw=0.8)
    axes[1].set_xscale("log")
    axes[1].set_xlabel("caminos")
    axes[1].set_title("Monte Carlo: EE ∝ 1/√M", fontsize=10)
    axes[1].legend(fontsize=8)
    for ax in axes:
        ax.grid(True, alpha=0.3)
    fig.tight_layout()
    paths.append(out_dir / "e024_binomial_mc.png")
    fig.savefig(paths[-1], dpi=120)
    plt.close(fig)

    # 5. Americana
    r_am = fd_price(**LS, kind="put", american=True, n_x=800, n_t=400, rannacher=2)
    eu = bs_price(r_am.S, LS["K"], LS["T"], LS["r"], LS["sigma"], kind="put")
    bnd = exercise_boundary()
    fig, axes = plt.subplots(1, 2, figsize=(11, 4))
    m = (r_am.S > 20) & (r_am.S < 60)
    axes[0].plot(r_am.S[m], r_am.V[m], lw=2, label="americana (EDP + penalización)")
    axes[0].plot(r_am.S[m], eu[m], "--", label="europea analítica")
    axes[0].plot(r_am.S[m], np.maximum(LS["K"] - r_am.S[m], 0), "k:", label="payoff")
    axes[0].axvline(LS["S"], color="gray", lw=0.8)
    axes[0].set_xlabel("S")
    axes[0].set_title("Put K = 40, r = 6%, σ = 20%, T = 1", fontsize=10)
    axes[0].legend(fontsize=8)
    axes[1].plot(bnd.index, bnd.values, "o-")
    axes[1].set_xlabel("τ = T - t (años)")
    axes[1].set_ylabel("S*(τ)")
    axes[1].set_title("Frontera de ejercicio: ejercer si S ≤ S*(τ)", fontsize=10)
    for ax in axes:
        ax.grid(True, alpha=0.3)
    fig.tight_layout()
    paths.append(out_dir / "e024_american.png")
    fig.savefig(paths[-1], dpi=120)
    plt.close(fig)
    return paths
