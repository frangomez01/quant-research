"""[025] IV por bid y ask, smile y superficie de SPY/QQQ (foto de Yahoo del cierre del 18-dic-2026)."""
from __future__ import annotations

import glob
import json
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

from qr.data.store import DATA_DIR, ROOT
from qr.options import chains as ch
from qr.options.iv import iv_european
from qr.options.pricing import bs_price
from qr.validation.report import to_jsonable

SYMBOLS = ("SPY", "QQQ")
PROCESSED = DATA_DIR / "processed" / "options"


def latest_snapshot(symbol: str) -> Path:
    files = sorted(glob.glob(str(ch.YAHOO_DIR / symbol / "*.parquet")))
    if not files:
        raise FileNotFoundError(f"sin fotos de {symbol}: python scripts/download_yahoo_chains.py {symbol}")
    return Path(files[-1])


def compute_iv(symbol: str, force: bool = False, forward: str = "implied") -> tuple[pd.DataFrame, dict]:
    """IV desamericanizada por bid y ask de las OTM; cacheada en data/processed (~2-3 min).

    forward = "implied": r de la letra y forward de cada vencimiento por paridad put-call
    (meta["forwards"] guarda la tabla); "exog": r de la letra y q de los dividendos de
    12 meses (lo pre-registrado).
    """
    path = latest_snapshot(symbol)
    df, meta = ch.load_yahoo(path)
    cache = PROCESSED / f"{symbol}_{path.stem}_iv_{forward}.parquet"
    fcache = cache.with_name(cache.stem + "_fwd.parquet")
    if cache.exists() and not force:
        iv = pd.read_parquet(cache)
        if fcache.exists():
            meta["forwards"] = pd.read_parquet(fcache)
        return iv, meta
    f = ch.quality_filter(df)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        if forward == "implied":
            iv, fwd = ch.add_iv_implied_forward(f, meta["r"], meta["q"], american=True)
            fwd.to_parquet(fcache, index=False)
            meta["forwards"] = fwd
            rq = iv["expiration"].map(fwd.set_index("expiration")["q"])
        else:
            iv = ch.add_iv(f, meta["r"], meta["q"], american=True)
            rq = pd.Series(meta["q"], index=iv.index)
        kind = np.where(iv["right"] == "C", "call", "put")
        for side in ("bid", "ask"):
            iv[f"iv_{side}_eu"] = iv_european(
                iv[side].to_numpy(), iv["spot"].to_numpy(), iv["strike"].to_numpy(), iv["T"].to_numpy(),
                meta["r"], rq.to_numpy(), kind,
            )
    PROCESSED.mkdir(parents=True, exist_ok=True)
    iv.to_parquet(cache, index=False)
    return iv, meta


# ---------------------------------------------------------------------------
# Varianza implícita sin modelo (fórmula del VIX) con bid, ask y centro
# ---------------------------------------------------------------------------
def model_free_variance(g: pd.DataFrame, r: float, q: float, price_col: str) -> float:
    """σ² = (2/T) Σ ΔK/K² e^{rT} Q(K) - (1/T)(F/K0 - 1)², con OTM de un vencimiento.

    Q(K) es la put si K < K0, la call si K > K0 y la media de ambas en K0 (Cboe usa el
    centro de la banda; aquí se puede pasar bid o ask para acotar).
    """
    T = g["T"].iloc[0]
    F = g["spot"].iloc[0] * np.exp((r - q) * T)
    puts = g[g["right"] == "P"].set_index("strike")[price_col]
    calls = g[g["right"] == "C"].set_index("strike")[price_col]
    strikes = np.array(sorted(set(puts.index) | set(calls.index)))
    below = strikes[strikes <= F]
    if len(below) == 0:
        return np.nan
    K0 = below.max()
    Q = pd.Series(index=strikes, dtype=float)
    Q[strikes < K0] = puts.reindex(strikes[strikes < K0]).to_numpy()
    Q[strikes > K0] = calls.reindex(strikes[strikes > K0]).to_numpy()
    Q[K0] = np.nanmean([puts.get(K0, np.nan), calls.get(K0, np.nan)])
    Q = Q.dropna()
    K = Q.index.to_numpy()
    dK = np.gradient(K) if len(K) > 1 else np.array([np.nan])
    return float(2 / T * np.sum(dK / K**2 * np.exp(r * T) * Q.to_numpy()) - (F / K0 - 1) ** 2 / T)


def vix_like(raw: pd.DataFrame, meta: dict, days: float = 30.0, forwards: pd.DataFrame | None = None) -> dict:
    """Réplica del VIX a 30 días con la cadena OTM completa (sin filtrar por IV)."""
    r, q = meta["r"], meta["q"]
    f = ch.quality_filter(raw)
    f = f.assign(center=0.5 * (f["bid"] + f["ask"]))
    exps = f.groupby("expiration")["T"].first().sort_values()
    d = exps * 365
    near = d[d <= days].index.max()
    nxt = d[d > days].index.min()
    out = {}
    for col in ("bid", "center", "ask"):
        w = []
        for e in (near, nxt):
            g = f[f["expiration"] == e]
            qe = q if forwards is None else float(forwards.set_index("expiration").loc[e, "q"])
            w.append((model_free_variance(g, r, qe, col) * exps[e], exps[e]))
        (w1, t1), (w2, t2) = w
        t = days / 365
        wt = w1 + (w2 - w1) * (t - t1) / (t2 - t1)
        out[col] = float(100 * np.sqrt(wt / t))
    out["near_days"], out["next_days"] = float(d[near]), float(d[nxt])
    return out


# ---------------------------------------------------------------------------
# Predicciones
# ---------------------------------------------------------------------------
def roundtrip_check() -> dict:
    """Ida y vuelta σ → precio → σ en una rejilla aleatoria de strikes, plazos y vols.

    El error en σ es |Δp|/vega: con vega minúscula (alas lejanas con vol baja) el redondeo
    del precio (~1e-14) ya da errores de 1e-8 en σ. Se informa el error en σ donde la vega
    es ≥ 0,01 y el error de reprecio en todos los casos con IV.
    """
    from qr.options.pricing import bs_greeks

    S, r, q = 100.0, 0.04, 0.01
    K, T = np.meshgrid(np.linspace(60, 160, 21), [7 / 365, 30 / 365, 0.5, 1, 2])
    sig = 0.05 + 0.6 * np.random.default_rng(0).random(K.shape)
    err_sig, err_px, n_nan = [], [], 0
    for kind in ("call", "put"):
        p = bs_price(S, K, T, r, sig, q, kind)
        iv = iv_european(p, S, K, T, r, q, kind)
        m = np.isfinite(iv)  # NaN = valor temporal < 1e-6, IV no identificable
        n_nan += int((~m).sum())
        vega = bs_greeks(S, K, T, r, sig, q, kind)["vega"]
        err_sig.append(np.max(np.abs(iv - sig)[m & (vega >= 0.01)]))
        err_px.append(np.max(np.abs(bs_price(S, K, T, r, np.where(m, iv, 0.2), q, kind) - p)[m]))
    return {"err_sigma_vega>=0.01": float(max(err_sig)), "err_reprecio": float(max(err_px)), "n_nan": n_nan,
            "n": 2 * K.size}


def skew_table(iv: pd.DataFrame) -> pd.DataFrame:
    ts = ch.atm_term_structure(iv)
    ts = ts[(ts["days"] >= 7) & (ts["days"] <= 366)].copy()
    ts["skew_ok"] = (ts["k-0.10"] > ts["atm"]) & (ts["atm"] > ts["k+0.05"])
    ts["pendiente_put"] = (ts["k-0.10"] - ts["atm"]) / 0.10  # vol por unidad de k
    return ts


def width_stats(iv: pd.DataFrame) -> dict:
    atm = iv[(iv["k"].abs() < 0.02) & (iv["days"].between(14, 92))]
    wing = iv[(iv["k"].abs() > 0.2) & (iv["days"] < 14)]
    return {
        "atm_14_92d_mediana_pts": float(100 * atm["iv_width"].median()),
        "atm_14_92d_max_pts": float(100 * atm["iv_width"].max()),
        "atm_n": len(atm),
        "alas_<14d_mediana_pts": float(100 * wing["iv_width"].median()) if len(wing) else np.nan,
        "alas_n": len(wing),
        "alas_sin_iv_bid": int(wing["iv_bid"].isna().sum()) if len(wing) else 0,
    }


def eep_stats(iv: pd.DataFrame) -> dict:
    d = iv.dropna(subset=["iv_ask", "iv_ask_eu"]).copy()
    d["eep_rel"] = d["eep_ask"] / d["ask"]
    d["div_pts"] = 100 * (d["iv_ask_eu"] - d["iv_ask"])
    puts = d[d["right"] == "P"]
    calls = d[d["right"] == "C"]
    by_t = puts.groupby(pd.cut(puts["days"], [0, 30, 90, 180, 400]), observed=True).agg(
        eep_rel_mediana=("eep_rel", "median"), eep_rel_max=("eep_rel", "max"), div_pts_max=("div_pts", "max")
    )
    return {
        "puts_eep_rel_max": float(puts["eep_rel"].max()),
        "puts_div_pts_max": float(puts["div_pts"].max()),
        "puts_frac_div_>0.1pts": float((puts["div_pts"] > 0.1).mean()),
        "calls_eep_rel_max": float(calls["eep_rel"].max()) if len(calls) else np.nan,
        "puts_por_plazo": by_t.reset_index().astype({"days": str}).to_dict(orient="records"),
    }


def run(force: bool = False) -> dict:
    out: dict = {"roundtrip": roundtrip_check()}
    for sym in SYMBOLS:
        iv, meta = compute_iv(sym, force=force)
        raw, _ = ch.load_yahoo(latest_snapshot(sym))
        ts = ch.atm_term_structure(iv)
        sk = skew_table(iv)
        bf = ch.butterfly_arbitrage(iv[iv["days"] >= 2], meta["r"])
        cal = ch.calendar_arbitrage(iv[iv["days"] >= 7])
        corr = float(sk[["days", "pendiente_put"]].corr(method="spearman").iloc[0, 1])
        iv_ex, _ = compute_iv(sym, forward="exog")
        gap_ex, gap_im = ch.put_call_gap(iv_ex), ch.put_call_gap(iv)
        fwd = meta.pop("forwards", None)
        out[sym] = {
            "meta": meta,
            "salto_put_call_k0_pts": {
                "exog_mediana_abs": float(gap_ex["gap_pts"].abs().median()),
                "exog_max_abs": float(gap_ex["gap_pts"].abs().max()),
                "implicito_mediana_abs": float(gap_im["gap_pts"].abs().median()),
                "implicito_max_abs": float(gap_im["gap_pts"].abs().max()),
            },
            "forwards": fwd.to_dict(orient="records") if fwd is not None else None,
            "atm_30d_forward_exog": ch.interp_days(ch.atm_term_structure(iv_ex), 30),
            "n_cotizaciones": len(raw),
            "n_otm_filtradas": len(iv),
            "n_sin_iv_bid": int(iv["iv_bid"].isna().sum()),
            "atm_30d": ch.interp_days(ts, 30),
            "atm_30d_bid": ch.interp_days(ts, 30, "atm_bid"),
            "atm_30d_ask": ch.interp_days(ts, 30, "atm_ask"),
            "vix_like": vix_like(raw, meta, forwards=fwd),
            "vix_like_forward_exog": vix_like(raw, meta),
            "skew_ok_frac": float(sk["skew_ok"].mean()),
            "skew_fallos": sk.loc[~sk["skew_ok"], ["expiration", "days"]].astype(str).to_dict(orient="records"),
            "spearman_pendiente_vs_plazo": corr,
            "term_structure": ts.to_dict(orient="records"),
            "ancho_banda": width_stats(iv),
            "eep": eep_stats(iv),
            "mariposas": {
                "n": len(bf),
                "arb_exec": int(bf["arb_exec"].sum()),
                "arb_centro": int(bf["arb_center"].sum()),
            },
            "calendarios": {
                "n": len(cal),
                "arb_exec": int(cal["arb_exec"].sum()) if len(cal) else 0,
                "arb_centro": int(cal["arb_center"].sum()) if len(cal) else 0,
            },
        }
    out["qqq_menos_spy_atm30_pts"] = 100 * (out["QQQ"]["atm_30d"] - out["SPY"]["atm_30d"])
    (ROOT / "reports").mkdir(exist_ok=True)
    (ROOT / "reports" / "e025_iv_surface.json").write_text(
        json.dumps(to_jsonable(out), indent=1, ensure_ascii=False, default=str)
    )
    return out


# ---------------------------------------------------------------------------
# Figuras
# ---------------------------------------------------------------------------
def make_figures(out_dir: Path | None = None) -> list[Path]:
    import matplotlib.pyplot as plt

    out_dir = out_dir or ROOT / "reports" / "figures"
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    data = {s: compute_iv(s) for s in SYMBOLS}

    # 1. Smiles con banda bid/ask
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5), sharey=True)
    for ax, sym in zip(axes, SYMBOLS, strict=True):
        iv, meta = data[sym]
        exps = iv.groupby("expiration")["days"].first()
        picks = [exps.index[np.argmin(np.abs(exps.to_numpy() - d))] for d in (7, 30, 91, 182, 364)]
        for e in dict.fromkeys(picks):
            g = iv[(iv["expiration"] == e) & iv["k"].between(-0.35, 0.2)].sort_values("k")
            line = ax.plot(g["k"], 100 * g["iv_center"], lw=1, label=f"{exps[e]:.0f} d")[0]
            ax.fill_between(g["k"], 100 * g["iv_bid"], 100 * g["iv_ask"], color=line.get_color(), alpha=0.25)
        ax.axvline(0, color="k", lw=0.6)
        ax.set_title(f"{sym} {meta['spot']:.2f}, cierre 18-dic-2026 (Yahoo)", fontsize=10)
        ax.set_xlabel("k = ln(K/F)")
        ax.grid(True, alpha=0.3)
        ax.set_ylim(5, 60)
        ax.legend(fontsize=8, title="banda = IV bid → IV ask", title_fontsize=8)
    axes[0].set_ylabel("IV (%)")
    fig.suptitle("[025] Smile por vencimiento: OTM (puts k<0, calls k≥0), IV desamericanizada")
    fig.tight_layout()
    paths.append(out_dir / "e025_smiles.png")
    fig.savefig(paths[-1], dpi=120)
    plt.close(fig)

    # 2. Estructura temporal ATM y skew
    fig, axes = plt.subplots(1, 2, figsize=(12, 4))
    for sym in SYMBOLS:
        iv, meta = data[sym]
        ts = ch.atm_term_structure(iv)
        line = axes[0].plot(ts["days"], 100 * ts["atm"], "o-", ms=3, label=f"{sym} ATM")[0]
        axes[0].fill_between(ts["days"], 100 * ts["atm_bid"], 100 * ts["atm_ask"], color=line.get_color(), alpha=0.3)
        sk = skew_table(iv)
        axes[1].plot(sk["days"], 100 * (sk["k-0.10"] - sk["atm"]), "o-", ms=3, label=sym)
    axes[0].axhline(data["SPY"][1]["vix_close"], color="k", ls="--", lw=1, label="VIX cierre")
    axes[0].set_xscale("log")
    axes[0].set_xlabel("días")
    axes[0].set_ylabel("IV ATM (%)")
    axes[0].legend(fontsize=8)
    axes[0].set_title("Estructura temporal ATM (banda bid/ask)", fontsize=10)
    axes[1].set_xscale("log")
    axes[1].set_xlabel("días")
    axes[1].set_ylabel("IV(k=-0,10) - IV ATM (puntos)")
    axes[1].set_title("Skew de puts: cae con el plazo", fontsize=10)
    axes[1].legend(fontsize=8)
    for ax in axes:
        ax.grid(True, which="both", alpha=0.3)
    fig.tight_layout()
    paths.append(out_dir / "e025_term_skew.png")
    fig.savefig(paths[-1], dpi=120)
    plt.close(fig)

    # 3. Superficie SPY (centro de la banda, solo descriptivo)
    iv, _ = data["SPY"]
    kg = np.linspace(-0.3, 0.12, 43)
    exps = iv.groupby("expiration")["days"].first()
    exps = exps[exps >= 5]
    Z = np.array([[ch.iv_at(iv[iv["expiration"] == e], k) for k in kg] for e in exps.index])
    fig = plt.figure(figsize=(9, 6))
    ax = fig.add_subplot(projection="3d")
    KK, DD = np.meshgrid(kg, np.log10(exps.to_numpy()))
    ax.plot_surface(KK, DD, 100 * np.ma.masked_invalid(Z), cmap="viridis", edgecolor="none", alpha=0.9)
    ax.set_xlabel("k = ln(K/F)")
    ax.set_ylabel("log10(días)")
    ax.set_zlabel("IV (%)")
    ax.set_title("[025] Superficie de IV de SPY (centro de la banda bid/ask; no operable)")
    ax.view_init(elev=25, azim=-130)
    fig.tight_layout()
    paths.append(out_dir / "e025_surface_spy.png")
    fig.savefig(paths[-1], dpi=120)
    plt.close(fig)

    # 4. Prima de ejercicio anticipado
    fig, ax = plt.subplots(figsize=(7, 4))
    d = iv[(iv["right"] == "P")].dropna(subset=["iv_ask", "iv_ask_eu"])
    sc = ax.scatter(d["k"], 100 * (d["iv_ask_eu"] - d["iv_ask"]), c=np.log10(d["days"]), s=6, cmap="plasma")
    fig.colorbar(sc, label="log10(días)")
    ax.axhline(0.1, color="k", ls="--", lw=0.8)
    ax.set_xlabel("k = ln(K/F)")
    ax.set_ylabel("IV europea - IV desamericanizada (puntos)")
    ax.set_title("[025] Sesgo de tratar como europeas las puts OTM de SPY (ask)", fontsize=10)
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    paths.append(out_dir / "e025_eep.png")
    fig.savefig(paths[-1], dpi=120)
    plt.close(fig)
    return paths
