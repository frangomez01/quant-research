"""[037b] Volatilidad objetivo sin apalancar: peso = min(1, target / vol realizada).

Solo emite un peso nuevo cuando difiere del último emitido en más de `band`; el resto de filas es NaN.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .indicators import realized_vol


def vol_target_targets(close: pd.Series, target: float = 0.12, window: int = 20,
                       band: float = 0.10) -> pd.DataFrame:
    df = close.to_frame()
    w = (target / realized_vol(df, window)).clip(upper=1.0).iloc[:, 0].to_numpy()
    out, last = np.full(len(w), np.nan), np.nan
    for t, x in enumerate(w):
        if np.isfinite(x) and (np.isnan(last) or abs(x - last) > band):
            out[t] = last = x
    return pd.DataFrame(out, index=close.index, columns=df.columns)
