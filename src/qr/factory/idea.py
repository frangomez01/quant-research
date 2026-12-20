"""Ficha de idea (YAML). Es el pre-registro: se commitea ANTES de ejecutar."""
from __future__ import annotations

import itertools
from dataclasses import dataclass, field
from pathlib import Path

import yaml

REQUIRED = ["id", "name", "hypothesis", "source", "prediction", "strategy", "universe", "benchmark"]
MAX_CONFIGS = 4


@dataclass
class Idea:
    id: str
    name: str
    hypothesis: str
    source: str
    prediction: str
    strategy: str
    universe: list[str] | str
    benchmark: str                      # "buy_and_hold" | "ew_monthly"
    params: dict = field(default_factory=dict)       # fijos
    grid: dict = field(default_factory=dict)         # {param: [valores]} -> producto cartesiano
    walk_forward: dict | None = None    # {"train_years": 5, "test_years": 1}; None = sin selección
    start: str | None = None
    eval_start: str | None = None       # solo se evalúa desde aquí (p. ej. tras la publicación); antes, calentamiento
    n_global: int | None = None         # N mínimo del DSR: pruebas de una tanda o que no están en trials.csv
    path: Path | None = None

    def configs(self) -> list[dict]:
        if not self.grid:
            return [dict(self.params)]
        keys = list(self.grid)
        return [{**self.params, **dict(zip(keys, vals))} for vals in itertools.product(*self.grid.values())]

    @property
    def n_configs(self) -> int:
        return len(self.configs())


def load_idea(path: str | Path) -> Idea:
    path = Path(path)
    d = yaml.safe_load(path.read_text(encoding="utf-8"))
    missing = [k for k in REQUIRED if not d.get(k)]
    if missing:
        raise ValueError(f"{path.name}: faltan campos {missing}")
    idea = Idea(**{k: v for k, v in d.items() if k in Idea.__dataclass_fields__}, path=path)
    if idea.benchmark not in ("buy_and_hold", "ew_monthly"):
        raise ValueError(f"benchmark desconocido: {idea.benchmark}")
    if idea.n_configs > MAX_CONFIGS:
        raise ValueError(f"{idea.n_configs} configuraciones > {MAX_CONFIGS}: parrilla demasiado grande")
    if idea.n_configs > 1 and not idea.walk_forward:
        raise ValueError("con más de una configuración hace falta walk_forward para elegir sin mirar el OOS")
    return idea
