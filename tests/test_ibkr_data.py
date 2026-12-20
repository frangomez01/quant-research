from datetime import date
from types import SimpleNamespace as Bar

import numpy as np
import pandas as pd
import pytest

pytest.importorskip("ib_async")
from qr.broker.history import Pacer, drop_unfinished, prepend, to_long
from qr.data.splice import SourceMismatch, splice
from tests.test_data import synth

CUT = pd.Timestamp("2023-01-03")


def test_splice_has_no_jump_and_uses_each_source():
    ya = synth(tickers=("SPY",))
    ib = ya.copy()
    ib["adj_close"] *= 1.07                                  # otra fecha de ajuste: nivel distinto, mismos retornos
    ib.loc[ib["date"] < CUT, "adj_close"] *= 0.5              # IBKR roto antes del corte: no debe usarse
    out, chk = splice(ya, ib, cutoff=CUT)
    r = out.set_index("date")["adj_close"].pct_change().dropna()
    want = ya.set_index("date")["adj_close"].pct_change().dropna()
    assert np.allclose(r, want)
    assert chk.loc["SPY", "corr"] > 0.9999


def test_splice_rejects_disagreement_after_cutoff():
    ya = synth(tickers=("SPY",))
    ib = ya.copy()
    ib.loc[ib["date"] >= "2023-06-01", "adj_close"] *= 0.5   # split sin ajustar
    with pytest.raises(SourceMismatch):
        splice(ya, ib, cutoff=CUT)


def bars(n, start=1):
    return [Bar(date=date(2024, 1, i), open=1, high=2, low=1, close=i, volume=9) for i in range(start, n + 1)]


def test_to_long_requires_same_dates():
    assert list(to_long("SPY", bars(5), bars(5))["adj_close"]) == [1, 2, 3, 4, 5]
    with pytest.raises(ValueError, match="mismas fechas"):
        to_long("SPY", bars(5), bars(4))
    with pytest.raises(LookupError):
        to_long("SPY", [], bars(4))


def test_prepend_checks_overlap():
    df = synth(tickers=("TLT",))
    new = df[df["date"] >= "2023-01-01"]
    assert len(prepend(df, new)) == len(df)
    with pytest.raises(ValueError, match="no casan"):
        prepend(df.assign(close=df["close"] * 1.1), new)


def test_unfinished_bar_is_dropped():
    df = pd.DataFrame({"date": pd.to_datetime(["2026-12-17", "2026-12-18"])})
    assert len(drop_unfinished(df, pd.Timestamp("2026-12-18 18:00", tz="UTC"))) == 1
    assert len(drop_unfinished(df, pd.Timestamp("2026-12-18 22:30", tz="UTC"))) == 2


def test_pacer_never_exceeds_window():
    now = [0.0]
    times = []
    p = Pacer(n=5, window=100, gap=1, clock=lambda: now[0], sleep=lambda s: now.__setitem__(0, now[0] + s))
    for _ in range(23):
        p.wait()
        times.append(now[0])
    assert all(b - a >= 100 for a, b in zip(times, times[5:], strict=False))
