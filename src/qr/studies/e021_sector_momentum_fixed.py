"""[021] Regla de [020] (top 3 por retorno 12-1, mensual) con los 9 SPDR sectoriales (RESEARCH_LOG [021])."""
from __future__ import annotations

import json
from pathlib import Path

from qr.backtest.costs import cost_vector
from qr.backtest.engine import run_backtest
from qr.data import load_prices, load_rf
from qr.data.store import ROOT
from qr.data.universe import SECTORS
from qr.strategies.base import periodic_rebalance
from qr.strategies.published import xs_momentum
from qr.validation.bootstrap import bootstrap_sharpe_diff
from qr.validation.stats import dsr

N_TRIALS = 45


def run(reports_dir: Path = ROOT / "reports", n_boot: int = 2000) -> int:
    t = list(SECTORS)
    px, rf, c = load_prices(t), load_rf(), cost_vector(t)
    tg = xs_momentum(252, 21, 3)(px)
    start = tg.dropna(how="all").index[0]
    s = run_backtest(px, tg, c, rf).slice(start)
    b = run_backtest(px, periodic_rebalance(freq="M")(px), c, rf).slice(start)
    es, eb = s.returns - s.rf, b.returns - b.rf
    out = {"desde": str(start.date()), "estrategia": s.summary(), "benchmark": b.summary(),
           "dsharpe": bootstrap_sharpe_diff(es, eb, n_boot), "dsr": float(dsr(es, N_TRIALS))}
    out["pasa"] = bool(out["dsr"] >= 0.95 and out["dsharpe"]["ci_low"] > 0)
    reports_dir.mkdir(parents=True, exist_ok=True)
    (reports_dir / "e021_sector_momentum_fixed.json").write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")
    print(json.dumps(out, indent=1, default=str))
    return 0
