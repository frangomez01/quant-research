from types import SimpleNamespace as NS

import pandas as pd
import pytest

pytest.importorskip("ib_async")
from qr.data.calendar import session_close, sessions
from qr.paper import sma200
from qr.paper.sma200 import (
    ORDER_REF,
    OrderRejectedError,
    TradingGuardError,
    check_order,
    decide,
    in_window,
    is_open,
    limit_price,
    new_fills,
    signal_from_closes,
    tick_at,
    usd_cash,
)

ASOF = pd.Timestamp("2026-12-29")


def closes(up: bool) -> pd.Series:
    cal = sessions()
    ix = cal[cal < ASOF][-260:]
    vals = range(100, 360) if up else range(360, 100, -1)
    return pd.Series([float(v) for v in vals], index=ix)


def test_signal_ignores_today_and_rejects_stale_data():
    c = closes(True)
    today = pd.concat([c, pd.Series([1.0], index=[ASOF])])  # vela de hoy a medias: no puede influir
    assert signal_from_closes(c, ASOF) == signal_from_closes(today, ASOF)
    assert signal_from_closes(c, ASOF)[3] == "2026-12-28"
    signal_from_closes(c.iloc[:-1], ASOF)
    with pytest.raises(ValueError, match="caducada"):
        signal_from_closes(c.iloc[:-2], ASOF)


def test_trades_only_when_signal_changes():
    d = decide("2026-12-29", closes(True), 328.0, 0)
    assert d.signal == 1 and d.order_qty == 303 and d.limit == pytest.approx(329.64)
    assert d.order_qty * d.limit <= sma200.CAPITAL_USD
    assert decide("2026-12-29", closes(True), 500.0, 303).order_qty == 0      # ya dentro: no se reajusta
    assert decide("2026-12-29", closes(False), 328.0, 0).order_qty == 0
    d = decide("2026-12-29", closes(False), 328.0, 303)
    assert d.order_qty == -303 and d.limit == pytest.approx(326.36)


def test_limit_respects_tick_and_crosses():
    rule = [(0, 0.0005), (100, 0.05), (500, 0.1)]
    assert tick_at(328, rule) == 0.05 and tick_at(500, rule) == 0.1 and tick_at(99.9, rule) == 0.0005
    assert limit_price(328.02, True, 0.05) == pytest.approx(329.70)
    assert limit_price(328.02, False, 0.05) == pytest.approx(326.35)


def test_guards():
    d = decide("2026-12-29", closes(True), 328.0, 0)
    check_order(d, usd_cash=1e6)
    with pytest.raises(TradingGuardError, match="margen"):
        check_order(d, usd_cash=50_000)
    with pytest.raises(TradingGuardError, match="capital"):
        check_order(d, usd_cash=1e6, capital=50_000)
    d.order_qty = -10
    with pytest.raises(TradingGuardError, match="corta"):
        check_order(d, usd_cash=1e6)
    with pytest.raises(TradingGuardError):
        decide("2026-12-29", closes(True), float("nan"), 0)


@pytest.mark.parametrize("utc, ok", [
    ("2026-12-29 16:19", True),    # 17:19 en Madrid
    ("2026-12-29 16:29", False), ("2026-12-29 16:50", False), ("2026-12-27 16:19", False),
    ("2026-07-06 15:19", True),    # verano
])
def test_window(utc, ok):
    assert in_window(pd.Timestamp(utc, tz="UTC")) is ok


def test_is_open_uses_ibkr_hours():
    h = "20261224:0800-20261224:1250;20261225:CLOSED;20261229:0800-20261229:1650"
    at = lambda s: pd.Timestamp(s, tz="UTC")
    assert is_open(h, "Europe/London", at("2026-12-29 16:19"))
    assert not is_open(h, "Europe/London", at("2026-12-24 16:19"))   # media sesión
    assert not is_open(h, "Europe/London", at("2026-12-25 16:19"))


def test_usd_cash():
    assert usd_cash([("$LEDGER-CashBalance", "EUR", "5"), ("$LEDGER-CashBalance", "USD", "7")]) == 7
    assert usd_cash([("CashBalance", "BASE", "5")]) == 0


def fill(exec_id, commission_id, ref=ORDER_REF):
    return NS(execution=NS(execId=exec_id, orderRef=ref, time="t", side="BOT", shares=1, price=1.0),
              commissionReport=NS(execId=commission_id, commission=2.0, currency="USD"))


def test_new_fills_waits_for_commission_and_skips_others():
    rows, pending = new_fills([fill("a", "a"), fill("b", ""), fill("c", "c", ref="otra"), fill("d", "d")], {"d"})
    assert [r["exec_id"] for r in rows] == ["a"] and pending == 1


class FakeTrader:
    """Sustituye a PaperTrader: SPY por encima de la SMA200 y una orden con el estado que se pida."""
    status = "Filled"
    placed = 0
    recorded = 0

    def is_open(self, now): return True
    def closes(self): return closes(True)
    def price(self): return 328.0
    def tick(self, price): return 0.05
    def position(self): return 0
    def disconnect(self): pass

    def place(self, d):
        FakeTrader.placed += 1
        return NS(orderStatus=NS(status=self.status, filled=0, avgFillPrice=0.0), log=[NS(message=""), NS(message="sin KID")])

    def record_fills(self):
        FakeTrader.recorded += 1
        return 1, 0


@pytest.fixture
def fake(monkeypatch, tmp_path):
    FakeTrader.placed = FakeTrader.recorded = 0
    monkeypatch.setattr(sma200, "PaperTrader", FakeTrader)
    monkeypatch.setattr(sma200, "JOURNAL", tmp_path / "j.csv")
    monkeypatch.setattr(sma200.journal_row, "__defaults__", (tmp_path / "j.csv",))
    return tmp_path / "j.csv"


NOW = pd.Timestamp("2026-12-29 16:19", tz="UTC")


def test_rejection_is_journaled_and_raises(fake, monkeypatch):
    monkeypatch.setattr(FakeTrader, "status", "Inactive")
    with pytest.raises(OrderRejectedError, match="sin KID"):
        sma200.run_once(now=NOW)
    j = pd.read_csv(fake)
    assert j["status"].tolist() == ["Inactive"] and j["message"].tolist() == ["sin KID"]


def test_one_order_per_day_then_only_fills(fake, monkeypatch):
    monkeypatch.setattr(FakeTrader, "status", "Filled")
    assert sma200.run_once(now=NOW)["status"] == "Filled"
    out = sma200.run_once(now=NOW + pd.Timedelta(minutes=5))
    late = sma200.run_once(now=NOW + pd.Timedelta(minutes=31))
    assert out["ejecuciones_nuevas"] == late["ejecuciones_nuevas"] == 1
    assert FakeTrader.placed == 1 and FakeTrader.recorded == 3


def test_outside_window_does_not_connect(fake, monkeypatch):
    monkeypatch.setattr(sma200, "PaperTrader", lambda: pytest.fail("no debe conectarse"))
    assert sma200.run_once(now=pd.Timestamp("2026-12-29 20:33", tz="UTC")) is None


@pytest.mark.parametrize("day, close", [
    ("2026-12-24", "13:00"), ("2026-11-27", "13:00"), ("2026-11-20", "16:00"), ("2026-07-02", "16:00"),
    ("2026-07-03", None),          # viernes festivo: el 4 cae en sábado
    ("2028-07-03", "13:00"), ("2027-12-24", None), ("2026-12-25", None), ("2026-12-31", "16:00"),
])
def test_session_close(day, close):
    assert session_close(pd.Timestamp(day)) == close
