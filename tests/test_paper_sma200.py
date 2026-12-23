import pandas as pd
import pytest

pytest.importorskip("ib_async")
from qr.data.calendar import session_close
from qr.paper.sma200 import (
    Decision,
    TradingGuardError,
    check_order,
    decide,
    in_window,
    signal_from_closes,
)


def closes(up: bool) -> pd.Series:
    ix = pd.bdate_range("2025-01-01", periods=260)
    vals = range(100, 360) if up else range(360, 100, -1)
    return pd.Series([float(v) for v in vals], index=ix)


def test_signal_ignores_today():
    c = closes(True)
    asof = c.index[-1]
    c2 = c.copy(); c2.iloc[-1] = 1.0  # el cierre de hoy (aún no existe) no puede influir
    assert signal_from_closes(c, asof) == signal_from_closes(c2, asof)


def test_decide_long_and_flat():
    d = decide(str(closes(True).index[-1].date()), closes(True), 100_000, 400.0, 0)
    assert d.signal == 1 and d.target_qty == 500 and d.order_qty == 500
    d = decide(str(closes(False).index[-1].date()), closes(False), 100_000, 400.0, 500)
    assert d.signal == 0 and d.order_qty == -500


def test_band_avoids_small_trades():
    d = decide(str(closes(True).index[-1].date()), closes(True), 100_000, 400.0, 490)  # 1,96×
    assert d.order_qty == 0


def test_guards():
    base = {"date": "2025-01-01", "prev_close": 1, "sma200": 1, "signal": 1, "target_lev": 2, "netliq": 100_000,
            "price": 400.0, "lev_before": 0}
    with pytest.raises(TradingGuardError):
        check_order(Decision(**base, pos_before=0, target_qty=600, order_qty=600))  # 2,4×
    with pytest.raises(TradingGuardError):
        check_order(Decision(**base, pos_before=0, target_qty=0, order_qty=-10))    # corto
    with pytest.raises(TradingGuardError):
        decide("2025-12-31", closes(True), 0.0, 400.0, 0)                            # sin saldo


def test_window():
    assert in_window(pd.Timestamp("2026-12-21 20:35", tz="UTC"))   # 15:35 ET, lunes
    assert not in_window(pd.Timestamp("2026-12-21 21:00", tz="UTC"))
    assert not in_window(pd.Timestamp("2026-12-25 20:35", tz="UTC"))  # Navidad


@pytest.mark.parametrize("utc, ok", [
    ("2026-12-24 17:33", True),    # 12:33 ET (18:33 en España): cierre a las 13:00
    ("2026-12-24 17:46", False),
    ("2026-12-24 20:33", False),   # 15:33 ET: el mercado ya cerró
    ("2026-12-23 17:33", False),   # día normal a las 12:33 ET
    ("2026-12-23 20:33", True),
    ("2026-12-23 20:45:40", True),
    ("2026-07-06 19:33", True),    # horario de verano
])
def test_window_early_close(utc, ok):
    assert in_window(pd.Timestamp(utc, tz="UTC")) is ok


def test_run_once_does_not_connect_after_early_close(monkeypatch):
    from qr.paper import sma200
    monkeypatch.setattr(sma200, "PaperTrader", lambda: pytest.fail("no debe conectarse con el mercado cerrado"))
    assert sma200.run_once(now=pd.Timestamp("2026-12-24 20:33", tz="UTC")) is None


@pytest.mark.parametrize("day, close", [
    ("2026-12-24", "13:00"), ("2026-11-27", "13:00"), ("2026-11-20", "16:00"), ("2026-07-02", "16:00"),
    ("2026-07-03", None),          # viernes festivo: el 4 cae en sábado
    ("2028-07-03", "13:00"), ("2027-12-24", None), ("2026-12-25", None), ("2026-12-31", "16:00"),
])
def test_session_close(day, close):
    assert session_close(pd.Timestamp(day)) == close


def test_netliq_usd_and_eur():
    from qr.paper.sma200 import netliq_usd
    assert netliq_usd([("NetLiquidation", "USD", "1000")]) == 1000
    eur = [("NetLiquidation", "EUR", "1000000"), ("ExchangeRate", "USD", "0.85"), ("ExchangeRate", "EUR", "1")]
    assert abs(netliq_usd(eur) - 1_000_000 / 0.85) < 1e-6
    with pytest.raises(TradingGuardError):
        netliq_usd([("NetLiquidation", "EUR", "1000")])


def test_netliq_ledger_tags_and_eurusd_quote():
    from qr.paper.sma200 import cash_by_currency, check_usd_funded, netliq_usd
    vals = [("$LEDGER-NetLiquidation", "EUR", "1000000"), ("$LEDGER-NetLiquidation", "BASE", "1000000"),
            ("$LEDGER-CashBalance", "EUR", "1000000"), ("$LEDGER-ExchangeRate", "EUR", "1")]
    with pytest.raises(TradingGuardError):
        netliq_usd(vals)                       # sin tipo USD ni cotización: no opera
    assert netliq_usd(vals, eurusd=1.10) == pytest.approx(1_100_000)
    assert cash_by_currency(vals) == {"EUR": 1_000_000.0}
    with pytest.raises(TradingGuardError):
        check_usd_funded(cash_by_currency(vals), 0, 1_100_000, 1.10)
    check_usd_funded({"USD": 1_100_000.0}, 0, 1_100_000, 1.10)
    check_usd_funded({"EUR": 1_000_000.0}, 100, 1_100_000, 1.10)  # ya invertido: no bloquea
