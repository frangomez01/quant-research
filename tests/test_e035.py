import numpy as np
import pandas as pd
import pytest

from qr.backtest.engine import run_backtest
from qr.broker.rth_bars import DownloadError, download, month_ends, request_month
from qr.strategies.ibs_moc import ibs_at, quality, session_frame, targets


class Pacer0:
    def wait(self):
        pass


def day(date: str, closes, close_time="16:00") -> pd.DataFrame:
    """Barras de 5 min con high = low = close = valor dado."""
    ix = pd.date_range(f"{date} 09:30", f"{date} {close_time}", freq="5min", inclusive="left",
                       tz="America/New_York").tz_convert("UTC")
    c = np.resize(np.asarray(closes, float), len(ix)) if np.ndim(closes) else np.full(len(ix), float(closes))
    return pd.DataFrame({"open": c, "high": c, "low": c, "close": c, "volume": 1.0}, index=ix)


def ramp(date, last15, **k):
    """Sube de 100 a 110 y los últimos 15 min valen `last15`."""
    d = day(date, 0, **k)
    v = np.linspace(100, 110, len(d))
    v[-3:] = last15
    return d.assign(open=v, high=v, low=v, close=v)


def test_signal_ignores_the_last_minutes():
    a, b = (session_frame(ramp("2023-03-15", x)) for x in (50.0, 500.0))
    assert ibs_at(a, 15).iloc[0] == ibs_at(b, 15).iloc[0] == pytest.approx(1.0)
    assert ibs_at(a, 0).iloc[0] == pytest.approx(0.0)      # con el cierre sí cambia


def test_half_day_uses_1245():
    b = session_frame(pd.concat([ramp("2023-11-22", 50.0), ramp("2023-11-24", 50.0, close_time="13:00")]))
    assert list(b.groupby("date")["session_close"].first()) == [960, 780]
    assert ibs_at(b, 15).tolist() == pytest.approx([1.0, 1.0])
    assert quality(b)["ok"].all()


def test_dst_and_incomplete_session():
    b = session_frame(pd.concat([day("2023-03-10", [1, 2]), day("2023-03-13", [1, 2]).iloc[:-10]]))
    assert b.groupby("date")["end"].min().tolist() == [575, 575]
    assert quality(b)["ok"].tolist() == [True, False]


def test_targets_and_engine_timing():
    ix = pd.bdate_range("2023-01-02", periods=5)
    x = pd.Series([0.9, 0.1, 0.3, 0.6, 0.9], index=ix)
    t = targets(x, ix)
    assert t["QQQ"].tolist()[:2] == [0.0, 1.0] and t["QQQ"].iloc[3] == 0.0 and np.isnan(t["QQQ"].iloc[2])
    px = pd.DataFrame({"QQQ": [100, 90, 99, 99, 50.0]}, index=ix)
    r = run_backtest(px, t, delay=0).returns
    # entra al cierre del día 2 (no sufre el -10%), gana +10%, sale al cierre del día 4 (no sufre el -50%)
    assert r.tolist() == pytest.approx([0.0, 0.10, 0.0, 0.0])


def test_missing_signal_keeps_position():
    ix = pd.bdate_range("2023-01-02", periods=4)
    t = targets(pd.Series([0.1, np.nan, 0.4, 0.8], index=ix), ix)["QQQ"]
    assert t.iloc[0] == 1.0 and t.iloc[1:3].isna().all() and t.iloc[3] == 0.0


def test_holdout_is_sealed():
    with pytest.raises(ValueError):
        month_ends("2023-01-01", "2024-02-01")
    assert month_ends("2023-11-01", "2024-01-01") == [pd.Timestamp("2024-01-01"), pd.Timestamp("2023-12-01")]


class FakeEvent:
    def __init__(self):
        self.h = []

    def __iadd__(self, f):
        self.h.append(f)
        return self

    def __isub__(self, f):
        self.h.remove(f)
        return self


class FakeIB:
    def __init__(self, error=None):
        self.errorEvent, self.error = FakeEvent(), error

    def sleep(self, s):
        pass

    def reqHistoricalData(self, *a, **k):
        if self.error:
            for h in self.errorEvent.h:
                h(1, 162, self.error, None)
        return []


def test_errors_are_not_saved_as_empty_months(tmp_path):
    with pytest.raises(DownloadError):
        request_month(FakeIB(), None, pd.Timestamp("2023-12-01"), Pacer0())
    with pytest.raises(DownloadError):
        download(FakeIB("pacing violation"), None, "X", "2023-10-01", "2024-01-01", Pacer0(), root=tmp_path, log=str)
    assert not list(tmp_path.rglob("*.parquet"))
    ib = FakeIB("HMDS query returned no data")
    assert download(ib, None, "X", "2023-01-01", "2024-01-01", Pacer0(), root=tmp_path, log=str) == 0
    assert len(list(tmp_path.rglob("*.parquet"))) == 4      # para tras 4 meses vacíos


def test_trades_and_alpha():
    from qr.studies.e035_ibs_moc import alpha, trades

    ix = pd.bdate_range("2023-01-02", periods=6)
    px = pd.DataFrame({"QQQ": [100, 100, 110, 121, 121, 60.5]}, index=ix)
    t = pd.DataFrame({"QQQ": [np.nan, 1.0, np.nan, 0.0, 1.0, np.nan]}, index=ix)
    r = run_backtest(px, t, cost_bps=0.0, delay=0)
    assert trades(r).tolist() == pytest.approx([0.21, -0.5])

    rng = np.random.default_rng(0)
    ix = pd.bdate_range("2000-01-03", periods=3000)
    px = pd.DataFrame({"QQQ": 100 * np.cumprod(1 + rng.normal(0, 0.01, 3000))}, index=ix)
    full = run_backtest(px, pd.DataFrame(1.0, index=ix, columns=["QQQ"]), delay=0)
    a = alpha(full, full)
    assert a["beta"] == pytest.approx(1.0) and abs(a["alpha_annual"]) < 1e-9
