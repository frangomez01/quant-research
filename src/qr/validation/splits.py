"""Particiones temporales: IS/OOS y walk-forward."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterator

import pandas as pd


@dataclass(frozen=True)
class Fold:
    train_start: pd.Timestamp
    train_end: pd.Timestamp   # inclusive
    test_start: pd.Timestamp
    test_end: pd.Timestamp    # inclusive


def is_oos_split(index: pd.DatetimeIndex, oos_start: str | pd.Timestamp | None = None,
                 oos_frac: float = 0.3) -> Fold:
    if oos_start is None:
        oos_start = index[int(len(index) * (1 - oos_frac))]
    oos_start = pd.Timestamp(oos_start)
    train = index[index < oos_start]
    test = index[index >= oos_start]
    return Fold(train[0], train[-1], test[0], test[-1])


def walk_forward(index: pd.DatetimeIndex, train_years: float = 5, test_years: float = 1,
                 anchored: bool = False) -> Iterator[Fold]:
    """Ventanas consecutivas; el test de cada fold empieza justo tras su train.

    anchored=True: el train siempre empieza en el primer dato (ventana creciente).
    """
    start = index[0]
    test_start = start + pd.DateOffset(days=int(round(train_years * 365.25)))
    step = pd.DateOffset(days=int(round(test_years * 365.25)))
    while True:
        test_end = test_start + step - pd.Timedelta(days=1)
        tr = index[(index >= (start if anchored else test_start - pd.DateOffset(days=int(round(train_years * 365.25)))))
                   & (index < test_start)]
        te = index[(index >= test_start) & (index <= test_end)]
        if len(te) == 0 or len(tr) == 0:
            return
        yield Fold(tr[0], tr[-1], te[0], te[-1])
        test_start = test_start + step
