"""[026] Prima de riesgo de volatilidad del S&P 500: VIX frente a la realizada posterior,
colas del short de varianza y prueba predictiva de Bollerslev-Tauchen-Zhou (2009)."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from qr.data.store import DATA_DIR, ROOT
from qr.data.universe import HOLDOUT_START
from qr.validation.report import to_jsonable

RAW = DATA_DIR / "raw" / "vrp"
N_TRIALS = 48
H_RV = 21  # sesiones de la realizada (≈ 30 días naturales del VIX)
H_RET = 63  # horizonte de la prueba B (3 meses)
OOS_START = "2000-01-01"


# ---------------------------------------------------------------------------
# Datos
# ---------------------------------------------------------------------------
def download(start: str = "1990-01-01") -> Path:
    """^VIX, ^GSPC y ^IRX de Yahoo → data/raw/vrp/daily.parquet (todo, sin cortar)."""
    from qr.data.sources import fetch_riskfree, fetch_yahoo

    px = fetch_yahoo(["^VIX", "^GSPC"], start=start)
    wide = px.pivot(index="date", columns="ticker", values="close").rename(columns={"^VIX": "vix", "^GSPC": "spx"})
    wide["rf"] = fetch_riskfree(start=start).reindex(wide.index).ffill()
    RAW.mkdir(parents=True, exist_ok=True)
    path = RAW / "daily.parquet"
    wide.to_parquet(path)
    return path


def load(end: pd.Timestamp = HOLDOUT_START) -> pd.DataFrame:
    """Diario hasta antes del holdout, con sesiones comunes a VIX y S&P 500."""
    df = pd.read_parquet(RAW / "daily.parquet")
    df = df[df.index < end].dropna(subset=["vix", "spx"])
    df["rf"] = df["rf"].ffill()
    return df


# ---------------------------------------------------------------------------
# Variables
# ---------------------------------------------------------------------------
def build(df: pd.DataFrame) -> pd.DataFrame:
    """Columnas diarias: VIX en decimal, realizada futura y pasada, VRPs, retornos futuros."""
    out = pd.DataFrame(index=df.index)
    r = np.log(df["spx"]).diff()
    r2 = r**2
    past = r2.rolling(H_RV).sum()  # t-20..t, conocida en t
    fut = past.shift(-H_RV)  # t+1..t+21
    out["vix"] = df["vix"] / 100
    out["rv_fut"] = np.sqrt(252 / H_RV * fut)
    out["rv_past"] = np.sqrt(252 / H_RV * past)
    out["vrp_vol"] = out["vix"] - out["rv_fut"]
    out["vrp_var"] = out["vix"] ** 2 - out["rv_fut"] ** 2
    # predictor BTZ en varianza mensual: VIX²/12 - Σ r² de 21 sesiones
    out["vrp_exante"] = out["vix"] ** 2 / 12 - past
    # exceso de retorno log de t a t+h; rf diario ≈ ^IRX/252
    rf_d = np.log1p(df["rf"].fillna(0) / 252)
    cum_r = r.fillna(0).cumsum()
    cum_rf = rf_d.cumsum()
    for h in (H_RV, H_RET):
        out[f"xret_{h}"] = (cum_r.shift(-h) - cum_r) - (cum_rf.shift(-h) - cum_rf)
    return out


def month_end(daily: pd.DataFrame) -> pd.DataFrame:
    """Último día de negociación de cada mes."""
    return daily.groupby(daily.index.to_period("M")).tail(1)


# ---------------------------------------------------------------------------
# Parte A
# ---------------------------------------------------------------------------
def short_variance(m: pd.DataFrame, cost_vol_pts: float = 0.0) -> pd.Series:
    """Retorno mensual del short de swap de varianza con nocional vega 1, en fracción de la
    vol de strike: (K² − RV²)/(2K²) − coste/K. Aproxima un short de swap de vol."""
    K, rv = m["vix"], m["rv_fut"]
    return (K**2 - rv**2) / (2 * K**2) - cost_vol_pts / 100 / K


def drawdown(ret: pd.Series) -> float:
    """MaxDD de un P&L aditivo (suma de retornos, sin capitalizar: no hay capital definido)."""
    eq = ret.cumsum()
    return float((eq - eq.cummax()).min())


def part_a(m: pd.DataFrame) -> dict:
    d = m.dropna(subset=["rv_fut"])
    pts = 100 * d["vrp_vol"]
    var = d["vrp_var"]
    worst = d.assign(rv_minus_vix=100 * (d["rv_fut"] - d["vix"])).nlargest(10, "rv_minus_vix")
    med_vix = float(d["vix"].median())
    sv0, sv1 = short_variance(d), short_variance(d, 1.0)

    def stats(x: pd.Series) -> dict:
        return {
            "media_mensual": float(x.mean()),
            "mediana_mensual": float(x.median()),
            "sharpe_anual": float(x.mean() / x.std() * np.sqrt(12)),
            "peor_mes": float(x.min()),
            "peor_mes_fecha": str(x.idxmin().date()),
            "peor_mes_/_mediana": float(-x.min() / x.median()),
            "skew": float(x.skew()),
            "maxdd_aditivo": drawdown(x),
            "frac_meses_positivos": float((x > 0).mean()),
        }

    by_level = d.groupby(pd.qcut(d["vix"], 4), observed=True).agg(
        vix_medio=("vix", "mean"), vrp_vol_media=("vrp_vol", "mean"), vrp_vol_p05=("vrp_vol", lambda s: s.quantile(0.05)),
        frac_pos=("vrp_vol", lambda s: (s > 0).mean()), n=("vix", "size")
    )
    return {
        "meses": len(d),
        "desde": str(d.index[0].date()),
        "hasta": str(d.index[-1].date()),
        "vrp_vol_media_pts": float(pts.mean()),
        "vrp_vol_mediana_pts": float(pts.median()),
        "vrp_vol_frac_pos": float((pts > 0).mean()),
        "vrp_var_skew": float(var.skew()),
        "vrp_var_kurt": float(var.kurt()),
        "vix_mediana": med_vix,
        "peores_10": [
            {"fecha": str(i.date()), "vix": float(100 * r.vix), "rv_fut": float(100 * r.rv_fut),
             "rv_menos_vix": float(r.rv_minus_vix), "vix_bajo_mediana": bool(r.vix < med_vix)}
            for i, r in worst.iterrows()
        ],
        "peores_10_con_vix_bajo_mediana": int((worst["vix"] < med_vix).sum()),
        # diagnóstico posterior: en puntos, los peores meses salen de VIX alto por escala;
        # ordenando por el retorno relativo del short de varianza
        "peores_10_relativos_con_vix_bajo_mediana": int((d.loc[sv0.nsmallest(10).index, "vix"] < med_vix).sum()),
        "peores_10_relativos": [str(i.date()) for i in sv0.nsmallest(10).index],
        "short_var_sin_coste": stats(sv0),
        "short_var_coste_1pt": stats(sv1),
        "por_cuartil_vix": by_level.reset_index().astype({"vix": str}).to_dict(orient="records"),
    }


# ---------------------------------------------------------------------------
# Parte B
# ---------------------------------------------------------------------------
def _hac_se(x: np.ndarray, lags: int) -> float:
    """Error estándar HAC (Newey-West, Bartlett) de la media de x."""
    x = x - x.mean()
    T = len(x)
    s = x @ x / T
    for L in range(1, lags + 1):
        w = 1 - L / (lags + 1)
        s += 2 * w * (x[L:] @ x[:-L]) / T
    return float(np.sqrt(s / T))


def ols_hac(y: np.ndarray, x: np.ndarray, lags: int) -> tuple[float, float, float]:
    """β, t HAC y R² de y = a + b x."""
    X = np.column_stack([np.ones_like(x), x])
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    e = y - X @ beta
    XtX_inv = np.linalg.inv(X.T @ X)
    u = X * e[:, None]
    S = u.T @ u
    for L in range(1, lags + 1):
        w = 1 - L / (lags + 1)
        G = u[L:].T @ u[:-L]
        S += w * (G + G.T)
    V = XtX_inv @ S @ XtX_inv
    r2 = 1 - e @ e / ((y - y.mean()) @ (y - y.mean()))
    return float(beta[1]), float(beta[1] / np.sqrt(V[1, 1])), float(r2)


def oos_forecast(m: pd.DataFrame, target: str, h_months: int, oos_start: str = OOS_START, min_obs: int = 60) -> pd.DataFrame:
    """Previsión expansiva sin look-ahead.

    En el mes t solo se usan pares (x_s, y_s) con s ≤ t − h_months − 1: el objetivo y_s
    cubre h·21 sesiones desde s, que pueden pasar de h meses naturales en unos días; con el
    mes de margen ya se conoce en t.
    """
    d = m[["vrp_exante", target]].dropna()
    rows = []
    idx = d.index
    for i, t in enumerate(idx):
        if t < pd.Timestamp(oos_start):
            continue
        train = d.iloc[: max(0, i - h_months)]
        if len(train) < min_obs:
            continue
        X = np.column_stack([np.ones(len(train)), train["vrp_exante"]])
        b = np.linalg.lstsq(X, train[target].to_numpy(), rcond=None)[0]
        rows.append({"date": t, "y": d[target].iloc[i], "f_model": b[0] + b[1] * d["vrp_exante"].iloc[i],
                     "f_mean": train[target].mean(), "beta": b[1]})
    return pd.DataFrame(rows).set_index("date")


def clark_west(fc: pd.DataFrame, lags: int) -> tuple[float, float, float]:
    """R²_OS de Campbell-Thompson y test de Clark-West (unilateral, HAC)."""
    from scipy.stats import norm

    e_m = fc["y"] - fc["f_model"]
    e_0 = fc["y"] - fc["f_mean"]
    r2_os = 1 - (e_m**2).sum() / (e_0**2).sum()
    f = e_0**2 - (e_m**2 - (fc["f_mean"] - fc["f_model"]) ** 2)
    t = f.mean() / _hac_se(f.to_numpy(), lags)
    return float(r2_os), float(t), float(1 - norm.cdf(t))


def part_b(m: pd.DataFrame) -> dict:
    out = {}
    for name, target, h in [("3m (prueba)", f"xret_{H_RET}", 3), ("1m (diagnóstico)", f"xret_{H_RV}", 1)]:
        d = m[["vrp_exante", target]].dropna()
        beta, t, r2 = ols_hac(d[target].to_numpy(), d["vrp_exante"].to_numpy(), lags=max(h, 1) + 2)
        fc = oos_forecast(m, target, h)
        r2_os, cw_t, cw_p = clark_west(fc, lags=h)
        sub = {}
        for lab, a, b in [("2000-2011", "2000", "2011"), ("2012-2023", "2012", "2023")]:
            s = fc.loc[a:b]
            sub[lab] = clark_west(s, lags=h)[0]
        # diagnóstico posterior (no cambia el veredicto): sin el mes de marzo de 2020
        r2_sin_2020_03 = clark_west(fc.drop(pd.Timestamp("2020-03-31"), errors="ignore"), lags=h)[0]
        out[name] = {
            "in_sample_1990_2023": {"beta": beta, "t_hac": t, "r2": r2, "n": len(d)},
            "oos": {"desde": str(fc.index[0].date()), "n": len(fc), "r2_os": r2_os, "cw_t": cw_t, "cw_p": cw_p,
                    "r2_os_subperiodos": sub, "r2_os_sin_2020_03_posthoc": r2_sin_2020_03, "beta_final": float(fc["beta"].iloc[-1])},
        }
    test = out["3m (prueba)"]["oos"]
    out["pasa"] = bool(test["r2_os"] > 0 and test["cw_p"] < 0.05)
    return out


def run() -> dict:
    daily = build(load())
    m = month_end(daily)
    res = {"parte_a": part_a(m), "parte_b": part_b(m), "n_trials": N_TRIALS}
    (ROOT / "reports").mkdir(exist_ok=True)
    (ROOT / "reports" / "e026_vrp.json").write_text(json.dumps(to_jsonable(res), indent=1, ensure_ascii=False))
    return res


# ---------------------------------------------------------------------------
# Figuras
# ---------------------------------------------------------------------------
def make_figures(out_dir: Path | None = None) -> list[Path]:
    import matplotlib.pyplot as plt

    out_dir = out_dir or ROOT / "reports" / "figures"
    out_dir.mkdir(parents=True, exist_ok=True)
    daily = build(load())
    m = month_end(daily).dropna(subset=["rv_fut"])
    paths = []

    fig, axes = plt.subplots(2, 1, figsize=(11, 7), sharex=True)
    axes[0].plot(m.index, 100 * m["vix"], lw=0.9, label="VIX (implícita a 30 días)")
    axes[0].plot(m.index, 100 * m["rv_fut"], lw=0.9, label="realizada S&P 500 en los 21 días siguientes")
    axes[0].set_ylabel("vol (%)")
    axes[0].legend(fontsize=8)
    axes[0].set_title("[026] VIX frente a la volatilidad realizada posterior (fin de mes, 1990-2023)", fontsize=10)
    v = 100 * m["vrp_vol"]
    axes[1].bar(m.index, v, width=25, color=np.where(v >= 0, "tab:green", "tab:red"))
    axes[1].axhline(v.mean(), color="k", ls="--", lw=0.8, label=f"media {v.mean():.1f} pts")
    axes[1].set_ylabel("VIX − RV (puntos)")
    axes[1].legend(fontsize=8)
    for ax in axes:
        ax.grid(True, alpha=0.3)
    fig.tight_layout()
    paths.append(out_dir / "e026_vrp_series.png")
    fig.savefig(paths[-1], dpi=120)
    plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(12, 4))
    sv = short_variance(m)
    axes[0].hist(100 * sv, bins=80, color="tab:blue")
    axes[0].axvline(100 * sv.median(), color="k", ls="--", lw=0.8, label=f"mediana {100 * sv.median():.1f}%")
    axes[0].set_xlabel("retorno mensual (% del nocional en vol)")
    axes[0].set_title(f"Short de varianza: skew {sv.skew():.1f}; peor mes {100 * sv.min():.0f}%", fontsize=10)
    axes[0].legend(fontsize=8)
    for c, lab in ((0.0, "sin coste"), (1.0, "coste 1 pt vol")):
        axes[1].plot(m.index, 100 * short_variance(m, c).cumsum(), label=lab)
    axes[1].set_title("Suma de P&L/K del short de varianza (NO es una curva de capital:\nsin capital definido, ago-2008 pierde 3 veces el nocional)", fontsize=9)
    axes[1].set_ylabel("Σ P&L/K (%)")
    axes[1].legend(fontsize=8)
    for ax in axes:
        ax.grid(True, alpha=0.3)
    fig.tight_layout()
    paths.append(out_dir / "e026_short_variance.png")
    fig.savefig(paths[-1], dpi=120)
    plt.close(fig)

    fc = oos_forecast(m, f"xret_{H_RET}", 3)
    e_m = (fc["y"] - fc["f_model"]) ** 2
    e_0 = (fc["y"] - fc["f_mean"]) ** 2
    fig, ax = plt.subplots(figsize=(10, 4))
    ax.plot(fc.index, (e_0 - e_m).cumsum(), lw=1.2)
    ax.axhline(0, color="k", lw=0.8)
    ax.set_title("[026] Parte B: ventaja acumulada del predictor VRP frente a la media (Σ e₀² − e²; > 0 = mejor)", fontsize=10)
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    paths.append(out_dir / "e026_btz_oos.png")
    fig.savefig(paths[-1], dpi=120)
    plt.close(fig)
    return paths
