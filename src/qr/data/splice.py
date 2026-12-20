"""Serie de precios del proyecto: Yahoo antes de CUTOFF, IBKR desde CUTOFF.

Motivo ([008]): antes de 2010 el ADJUSTED_LAST de IBKR omite dividendos (casi todos los
anteriores a 2006) y los splits de IWM y EFA del 2005-06-09 (-50% y -67% falsos). Desde 2010
las dos fuentes coinciden, y esa coincidencia se comprueba en cada construcción.
"""
from __future__ import annotations

import pandas as pd

CUTOFF = pd.Timestamp("2010-01-01")


class SourceMismatch(ValueError):
    pass


def compare(a: pd.DataFrame, b: pd.DataFrame) -> dict:
    """Compara retornos ajustados de un ticker en las fechas comunes."""
    x = a.set_index("date")["adj_close"]
    y = b.set_index("date")["adj_close"]
    ix = x.index.intersection(y.index)
    rx, ry = x[ix].pct_change().dropna(), y[ix].pct_change().dropna()
    n = len(rx)
    return {"n": n, "corr": float(rx.corr(ry)),
            "cagr_gap": float(((1 + rx).prod() / (1 + ry).prod()) ** (252 / n) - 1),
            "dias_gap_50pb": int(((rx - ry).abs() > 0.005).sum()),
            "fechas_distintas": len(x.index.symmetric_difference(y.index))}


def splice(yahoo: pd.DataFrame, ibkr: pd.DataFrame, cutoff: pd.Timestamp = CUTOFF,
           max_cagr_gap: float = 0.001, min_corr: float = 0.999) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Devuelve (precios en formato largo, tabla de control). Falla si las fuentes no coinciden tras cutoff.

    El adj_close de Yahoo se reescala para que ambas series coincidan el primer día de IBKR, así el
    retorno de empalme es el de Yahoo y no aparece un salto artificial.
    """
    parts, checks = [], []
    for tk in sorted(ibkr["ticker"].unique()):
        ib, ya = (d[d["ticker"] == tk].sort_values("date") for d in (ibkr, yahoo))
        new, old = ib[ib["date"] >= cutoff], ya[ya["date"] < cutoff].copy()
        c = {"ticker": tk, **compare(new, ya[ya["date"] >= cutoff])}
        checks.append(c)
        if abs(c["cagr_gap"]) > max_cagr_gap or c["corr"] < min_corr:
            raise SourceMismatch(f"IBKR y Yahoo no coinciden desde {cutoff.date()}: {c}")
        if len(old):
            first = new["date"].iloc[0]
            ref = ya.loc[ya["date"] == first, "adj_close"]
            if ref.empty:
                raise SourceMismatch(f"{tk}: Yahoo no tiene {first.date()}, no se puede empalmar")
            old["adj_close"] *= new["adj_close"].iloc[0] / ref.iloc[0]
        parts += [old, new]
    out = pd.concat(parts, ignore_index=True)
    return out, pd.DataFrame(checks).set_index("ticker")
