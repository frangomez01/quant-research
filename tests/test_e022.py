import numpy as np
import pandas as pd

from qr.studies.e022_industry_lowvol_reversal import lowvol_weights, reversal_weights


def _panel(n=80, k=6, seed=0):
    ix = pd.period_range("2000-01", periods=n, freq="M")
    rng = np.random.default_rng(seed)
    vols = np.linspace(0.02, 0.10, k)
    return pd.DataFrame(rng.normal(0.01, 1, (n, k)) * vols, index=ix, columns=list("abcdef"[:k]))


def test_lowvol_picks_quiet_assets_and_is_causal():
    r = _panel()
    w = lowvol_weights(r, top=2)
    assert w.dropna().iloc[-1][["a", "b"]].sum() == 1.0
    r2 = r.copy(); r2.iloc[50:] = 0.9
    assert lowvol_weights(r2, top=2).iloc[:51].equals(w.iloc[:51])


def test_reversal_window_excludes_last_12_months():
    r = _panel()
    w = reversal_weights(r, top=2)
    r2 = r.copy(); r2.iloc[60:72] = -0.5  # meses t-12..t-1 de t=72: no deben cambiar el peso de t=72
    w2 = reversal_weights(r2, top=2)
    assert w.iloc[:73].equals(w2.iloc[:73])
    assert np.allclose(w.dropna().sum(axis=1), 1.0)
