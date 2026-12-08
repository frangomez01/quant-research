"""Registro de pruebas (versionado en git): de aquí sale el N global del DSR.

N global = suma de n_configs de cada idea distinta (re-ejecutar la misma ficha no suma;
cambiar la parrilla exige una ficha nueva con id nuevo).
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

COLUMNS = ["run_id", "idea_id", "name", "n_configs", "timestamp", "git_commit", "data_hash",
           "oos_start", "oos_end", "sharpe", "bench_sharpe", "dsharpe_lo", "dsharpe_hi",
           "dsr", "n_global", "max_dd", "bench_dd", "verdict"]


class Ledger:
    def __init__(self, path: Path):
        self.path = Path(path)

    def read(self) -> pd.DataFrame:
        if not self.path.exists():
            return pd.DataFrame(columns=COLUMNS)
        return pd.read_csv(self.path, dtype={"idea_id": str})

    def n_global(self, extra: tuple[str, int] | None = None) -> int:
        df = self.read()
        per = df.groupby("idea_id")["n_configs"].last().to_dict() if len(df) else {}
        if extra:
            per[extra[0]] = extra[1]
        return int(sum(per.values()))

    def append(self, row: dict) -> None:
        df = pd.concat([self.read(), pd.DataFrame([row])], ignore_index=True)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        df[COLUMNS].to_csv(self.path, index=False)
