"""Informe mensual del paper SMA200 ([016], fase 6). Ejecutar en el PC, donde están el diario y las ejecuciones.

Uso:  python scripts/paper_report.py 2027-01
Lee data/paper/sma200_journal.csv y sma200_fills.csv; baja SPY y ^IRX de Yahoo; escribe reports/paper/sma200_<mes>.md/json.
"""
import json
import sys

import pandas as pd

from qr.data.sources import fetch_riskfree, fetch_yahoo
from qr.data.store import ROOT
from qr.paper import report
from qr.paper.sma200 import FILLS, JOURNAL

if __name__ == "__main__":
    month = sys.argv[1] if len(sys.argv) > 1 else str((pd.Timestamp.today() - pd.offsets.MonthBegin(1)).to_period("M"))
    start = str((pd.Period(month, "M").start_time - pd.Timedelta(days=450)).date())
    end = str((pd.Period(month, "M").end_time + pd.Timedelta(days=5)).date())
    spy = fetch_yahoo(["SPY"], start=start, end=end).set_index("date")
    rf = fetch_riskfree(start, end)
    r = report.monthly(report.load_journal(JOURNAL), report.load_fills(FILLS), spy["adj_close"], spy["close"], rf, month)
    out = ROOT / "reports" / "paper"
    out.mkdir(parents=True, exist_ok=True)
    (out / f"sma200_{month}.json").write_text(json.dumps(r, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
    md = report.to_markdown(r)
    (out / f"sma200_{month}.md").write_text(md, encoding="utf-8")
    print(md)
