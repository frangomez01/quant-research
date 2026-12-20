"""Fábrica de estrategias: ejecuta fichas de idea pre-registradas.

Uso:  python scripts/run_idea.py ideas/007_turn_of_month.yaml [más fichas...]
      python scripts/run_idea.py --ranking
"""
import sys

from qr.factory.ledger import Ledger
from qr.factory.runner import run_idea
from qr.data.store import ROOT


def main(args: list[str]) -> int:
    if not args or args == ["--ranking"]:
        df = Ledger(ROOT / "ideas" / "trials.csv").read()
        cols = ["idea_id", "name", "oos_start", "oos_end", "sharpe", "bench_sharpe",
                "dsharpe_lo", "dsharpe_hi", "dsr", "n_global", "verdict"]
        print(df.drop_duplicates("idea_id", keep="last").sort_values("dsr", ascending=False)[cols].to_string(index=False))
        print(f"\nN global actual: {Ledger(ROOT / 'ideas' / 'trials.csv').n_global()}")
        return 0
    for a in args:
        run_idea(a)
        print()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
