"""[033] Fase 0: tabla de fuentes y comparación CFD / Yahoo / futuros. Sin resultados de operaciones.

Uso:  python scripts/e033_phase0.py      # tras e033_download_yahoo.py y e033_download_ibkr.py
Salida: reports/e033_phase0.json y consola.
"""
from __future__ import annotations

import json
import sys

import pandas as pd

from qr.broker.index_history import IB_1M, load
from qr.data.store import ROOT
from qr.data.yahoo_intraday import YAHOO_1M
from qr.studies.e033_ict_data import (
    active_contract,
    align,
    compare_signals,
    coverage,
    frequency,
    join_active,
    price_diff,
    quality,
    rth_counts,
)


def futures() -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    c = {r: {p.name.split("_")[-1]: load(p.name) for p in sorted(IB_1M.glob(f"FUT_{r}_*"))} for r in ("NQ", "ES")}
    act = active_contract(c["NQ"])
    rolls = act[act != act.shift(1)]
    return join_active(c["NQ"], act), join_active(c["ES"], act), {str(k.date()): v for k, v in rolls.items()}


def main() -> int:
    d = pd.read_parquet(YAHOO_1M.parent / "nq_es_daily.parquet")
    daily = d[d["ticker"] == "NQ=F"].set_index("date")["close"]
    fnq, fes, rolls = futures()
    src = {"yahoo": tuple(pd.read_parquet(YAHOO_1M / f"{t}_F.parquet") for t in ("NQ", "ES")),
           "futuros_ibkr": (fnq, fes),
           "cfd_ibkr": (load("CFD_NQ_MIDPOINT"), load("CFD_ES_MIDPOINT"))}
    out: dict = {"rolls": rolls, "fuentes": {}, "comparacion": {}}
    for name, (nq, es) in src.items():
        out["fuentes"][name] = {"calidad_nq": quality(nq), "calidad_es": quality(es),
                                "cobertura": coverage(nq, es, daily.index), "frecuencia": frequency(nq, es, daily)}
        c = rth_counts(align(nq, es)[0])
        out["fuentes"][name]["por_ano"] = {
            int(y): {"sesiones": len(g), "velas_rth_mediana": float(g.median()), "minimo": int(g.min())}
            for y, g in c.groupby(c.index.year)}
        print(name, json.dumps(out["fuentes"][name], ensure_ascii=False), flush=True)
    for a, b in (("cfd_ibkr", "yahoo"), ("futuros_ibkr", "yahoo"), ("cfd_ibkr", "futuros_ibkr")):
        out["comparacion"][f"{a} vs {b}"] = r = {
            "precio_nq": price_diff(src[a][0], src[b][0]), "precio_es": price_diff(src[a][1], src[b][1]),
            "senales": compare_signals(src[a], src[b])}
        print(a, "vs", b, json.dumps(r, ensure_ascii=False), flush=True)
    (ROOT / "reports" / "e033_phase0.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
