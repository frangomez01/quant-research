"""Calendario NYSE por regla: se conoce de antemano, así que usarlo no es look-ahead.

No incluye cierres imprevistos (11-S, huracán Sandy, funerales de Estado): en su momento
nadie podía anticiparlos, y la estrategia tampoco.
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np
import pandas as pd
from pandas.tseries.holiday import (
    AbstractHolidayCalendar,
    GoodFriday,
    Holiday,
    USLaborDay,
    USMartinLutherKingJr,
    USMemorialDay,
    USPresidentsDay,
    USThanksgivingDay,
    nearest_workday,
    sunday_to_monday,
)


class NYSE(AbstractHolidayCalendar):
    rules = [  # noqa: RUF012
        Holiday("NewYear", month=1, day=1, observance=sunday_to_monday),  # en sábado no se traslada
        Holiday("MLK", month=1, day=1, offset=USMartinLutherKingJr.offset, start_date="1998-01-01"),
        USPresidentsDay, GoodFriday, USMemorialDay,
        Holiday("Juneteenth", month=6, day=19, observance=nearest_workday, start_date="2022-01-01"),
        Holiday("July4", month=7, day=4, observance=nearest_workday),
        USLaborDay, USThanksgivingDay,
        Holiday("Christmas", month=12, day=25, observance=nearest_workday),
    ]


@lru_cache(maxsize=1)
def sessions(start: str = "1990-01-01", end: str = "2040-12-31") -> pd.DatetimeIndex:
    days = pd.bdate_range(start, end)
    return days[~days.isin(NYSE().holidays(start, end))]


def session_close(day: pd.Timestamp) -> str | None:
    """Hora de cierre (Nueva York) de la sesión: "16:00", "13:00" si es cierre anticipado, None si no hay sesión.

    Cierres anticipados por regla: 3 de julio, viernes tras Acción de Gracias y 24 de diciembre, cuando son
    sesión. Comprobado con el calendario de NYSE para 2026; pensado para operar en vivo, no para fechar
    el histórico, porque en años antiguos hubo otras excepciones.
    """
    day = pd.Timestamp(day).normalize()
    if day not in sessions():
        return None
    black_friday = day.month == 11 and day.weekday() == 4 and 23 <= day.day <= 29
    early = (day.month, day.day) in {(7, 3), (12, 24)} or black_friday
    return "13:00" if early else "16:00"


def month_position(index: pd.DatetimeIndex) -> pd.DataFrame:
    """Para cada fecha: nº de sesión del mes (1 = primera) y sesiones que quedan después en el mes."""
    s = sessions()
    per = s.to_period("M")
    df = pd.DataFrame({"day": 1}, index=s)
    df["day"] = df["day"].groupby(per).cumsum()
    df["left"] = df["day"].groupby(per).transform("max") - df["day"]
    ix = np.clip(s.searchsorted(index), 0, len(s) - 1)
    return pd.DataFrame(df.to_numpy()[ix], index=index, columns=["day", "left"])
