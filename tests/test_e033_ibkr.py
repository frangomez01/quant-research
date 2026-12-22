"""[033] Descarga de IBKR con una conexión simulada."""
from types import SimpleNamespace

import pandas as pd
import pytest

from qr.broker.history import Pacer
from qr.broker.index_history import (
    HistoryPermissionError,
    Requester,
    TransientError,
    classify,
    download,
    last_saturday,
    load,
)


class Event(list):
    def __iadd__(self, f):
        self.append(f)
        return self


class FakeIB:
    def __init__(self, answers):
        self.answers, self.calls, self.errorEvent = list(answers), [], Event()

    def sleep(self, s):
        pass

    def reqHistoricalData(self, c, endDateTime, **kw):
        self.calls.append(endDateTime)
        a = self.answers.pop(0)
        if isinstance(a, str):
            for f in self.errorEvent:
                f(1, 162, a, c)
            return []
        return [SimpleNamespace(date=pd.Timestamp(t, tz="UTC"), open=1, high=2, low=0, close=1, volume=5) for t in a]


def req(*answers):
    ib = FakeIB(answers)
    return Requester(ib, Pacer(gap=0, sleep=ib.sleep)), ib


START, END = pd.Timestamp("2026-11-20", tz="UTC"), pd.Timestamp("2026-12-05", tz="UTC")


def test_reanudable_y_por_semanas(tmp_path):
    r, ib = req(["2026-12-01 15:00", "2026-12-01 15:01"], ["2026-11-24 15:00"], "HMDS query returned no data")
    assert download(r, None, "x", "TRADES", START, END, tmp_path, log=lambda m: None) == 3
    assert len(ib.calls) == 3
    r2, ib2 = req()
    assert download(r2, None, "x", "TRADES", START, END, tmp_path, log=lambda m: None) == 3
    assert ib2.calls == [] and len(load("x", tmp_path)) == 3


def test_permiso_no_reintenta(tmp_path):
    r, ib = req("No market data permissions for CME FUT")
    with pytest.raises(HistoryPermissionError):
        download(r, None, "x", "TRADES", START, END, tmp_path, log=lambda m: None)
    assert len(ib.calls) == 1 and not list((tmp_path / "x").glob("*.parquet"))


def test_timeout_no_se_guarda_como_vacio(tmp_path):
    r, _ = req([], [], [])
    with pytest.raises(TransientError):
        download(r, None, "x", "TRADES", START, END, tmp_path, log=lambda m: None)
    assert not list((tmp_path / "x").glob("*.parquet"))


def test_last_saturday():
    assert last_saturday(pd.Timestamp("2026-12-21 22:00", tz="UTC")) == pd.Timestamp("2026-12-19", tz="UTC")
    assert last_saturday(pd.Timestamp("2026-12-19 10:00", tz="UTC")) == pd.Timestamp("2026-12-19", tz="UTC")


def test_mensajes_en_espanol():
    assert classify(["162 Mensaje de error ...: la consulta HMDS no ha generado datos: IBUST100@SMART Midpoint"]) == "empty"
    assert classify(["162 No tiene permisos de datos de mercado para CME"]) == "permission"
    assert classify([]) == "other"
