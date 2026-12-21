import asyncio
import math
from datetime import UTC, datetime

import pandas as pd
import pytest

pytest.importorskip("ib_async")
from ib_async import IB, Option, Ticker

from qr.broker.chains import (
    captured_today,
    coverage,
    in_window,
    monthly_expirations,
    price,
    quote_row,
    save_chain,
    select_strikes,
    spot,
)
from qr.broker.paper import (
    CLIENT_BLOCKED,
    IB_BLOCKED,
    OrdersDisabledError,
    PaperIB,
    PaperOnlyError,
    check_accounts,
    mask,
)


@pytest.fixture
def fake_socket(monkeypatch):
    """Sustituye la conexión real; registra si se llega a intentar y con qué argumentos."""
    calls = []

    async def connect(self, *args, **kwargs):
        calls.append((args, kwargs))
        return self

    monkeypatch.setattr(IB, "connectAsync", connect)
    return calls


def with_accounts(monkeypatch, accounts):
    dropped = []
    monkeypatch.setattr(IB, "managedAccounts", lambda self: accounts)
    monkeypatch.setattr(IB, "disconnect", lambda self: dropped.append(id(self)))
    return dropped


@pytest.mark.parametrize("port", [7496, 4001, 0, 7498])
def test_non_paper_ports_never_open_a_socket(port, fake_socket):
    with pytest.raises(PaperOnlyError):
        asyncio.run(PaperIB().connectAsync(port=port))
    assert fake_socket == []


def test_remote_host_never_opens_a_socket(fake_socket):
    with pytest.raises(PaperOnlyError):
        asyncio.run(PaperIB().connectAsync(host="10.0.0.5"))
    assert fake_socket == []


@pytest.mark.parametrize("accounts", [["U1234567"], ["DU1234567", "U1234567"], [], ["DUX"], [""]])
def test_live_account_on_paper_port_is_disconnected(accounts, fake_socket, monkeypatch):
    dropped = with_accounts(monkeypatch, accounts)
    ib = PaperIB()  # se compara por id: otras instancias se desconectan al destruirse
    with pytest.raises(PaperOnlyError):
        asyncio.run(ib.connectAsync(port=4002))
    assert id(ib) in dropped


@pytest.mark.parametrize("port", [7497, 4002])
def test_paper_session_connects_read_only(port, fake_socket, monkeypatch):
    dropped = with_accounts(monkeypatch, ["DU1234567"])
    ib = PaperIB()
    asyncio.run(ib.connectAsync(port=port))
    assert id(ib) not in dropped
    assert fake_socket[0][1]["readonly"] is True


def test_paper_account_formats():
    check_accounts(["DU1234567", "DUN123456"])
    assert mask("DU1234567") == "DU*****67"


def test_orders_are_blocked_at_both_levels():
    ib = PaperIB()
    for name in IB_BLOCKED:
        with pytest.raises(OrdersDisabledError):
            getattr(ib, name)()
    for name in CLIENT_BLOCKED:
        with pytest.raises(OrdersDisabledError):
            getattr(ib.client, name)()


def test_price_missing_vs_zero_bid():
    assert price(0.0) == 0.0
    for x in (-1.0, math.nan, None, math.inf):
        assert math.isnan(price(x))


def test_spot_fallbacks():
    assert spot(Ticker(bid=99.0, ask=101.0, last=5.0)) == 100.0
    assert spot(Ticker(bid=-1.0, ask=-1.0, last=98.0)) == 98.0
    assert spot(Ticker(bid=-1.0, ask=-1.0, last=math.nan, close=97.0)) == 97.0
    assert math.isnan(spot(Ticker(bid=-1.0, ask=-1.0, last=math.nan, close=math.nan)))


def test_selection():
    exps = ["20261221", "20261231", "20270115", "20270122", "20270219", "20270319"]
    assert monthly_expirations(exps, "20261220") == ["20270115", "20270219"]
    assert monthly_expirations(exps, "20270115") == ["20270219", "20270319"]
    assert monthly_expirations(["20250417", "20250418"], "20250401", 30) == ["20250417"]   # Viernes Santo
    assert select_strikes([90, 97, 100, 103, 110], 100, 0.03) == [97, 100, 103]


def make_chain():
    ts = datetime(2026, 12, 21, 15, 30, tzinfo=UTC)
    c = Option("SPY", "20261231", 600.0, "C", "SMART", "100", "USD")
    quotes = [(1.0, 1.1), (0.0, 0.05), (-1.0, -1.0), (2.0, 1.9)]
    return pd.DataFrame([quote_row(Ticker(contract=c, bid=b, ask=a, marketDataType=3), Ticker(bid=600.5, ask=601.5), ts)
                         for b, a in quotes])


def test_chain_roundtrip_is_immutable(tmp_path):
    df = make_chain()
    path = save_chain(df, tmp_path)
    assert path.relative_to(tmp_path).as_posix() == "raw/options/ibkr/SPY/20261221T153000Z.parquet"
    back = pd.read_parquet(path)
    assert str(back["ts_utc"].dt.tz) == "UTC"
    assert back["bid"].isna().sum() == 1
    with pytest.raises(FileExistsError):
        save_chain(df, tmp_path)


def test_coverage_counts_usable_quotes():
    assert coverage(make_chain()) == {"filas": 4, "con_bid_ask": 2, "cruzadas": 1, "con_iv": 0,
                                      "tipos_dato": [3]}


@pytest.mark.parametrize("utc,ok", [
    ("2026-12-21 16:05", True), ("2026-12-21 15:59", False), ("2026-12-21 16:31", False),
    ("2026-07-06 15:05", True), ("2026-07-06 16:05", False),         # horario de verano
    ("2026-12-25 16:05", False), ("2026-12-20 16:05", False),        # festivo y domingo
])
def test_capture_window(utc, ok):
    assert in_window(pd.Timestamp(utc, tz="UTC")) is ok


def test_captured_today_ignores_captures_outside_window(tmp_path):
    folder = tmp_path / "raw" / "options" / "ibkr" / "SPY"
    folder.mkdir(parents=True)
    now = pd.Timestamp("2026-12-21 16:20", tz="UTC")
    (folder / "20261221T143500Z.parquet").touch()
    assert not captured_today("SPY", now, tmp_path)
    (folder / "20261221T160900Z.parquet").touch()
    assert captured_today("SPY", now, tmp_path)


def test_intraday_chunks_resume_and_stop_on_empty(tmp_path):
    from types import SimpleNamespace

    import pandas as pd

    from qr.broker.history import Pacer
    from qr.broker.intraday import fetch_chunks, load_chunks

    calls = []

    class FakeIB:
        def reqHistoricalData(self, contract, endDateTime, **kw):
            calls.append(endDateTime)
            end = pd.Timestamp(endDateTime.replace("-", " "), tz="UTC")
            if end < pd.Timestamp("2023-10-01", tz="UTC"):
                return []
            return [SimpleNamespace(date=end - pd.Timedelta(hours=h), open=1, high=2, low=0.5, close=1.5) for h in range(3)]

        def sleep(self, s):
            pass

    pacer = Pacer(gap=0, sleep=lambda s: None)
    fetch_chunks(FakeIB(), None, "X", "BID", "1 hour", pd.Timestamp("2020-01-01"), pd.Timestamp("2024-01-01", tz="UTC"),
                 pacer=pacer, out_dir=tmp_path, max_empty=2, log=lambda m: None)
    assert len(calls) == 6                     # ene, dic, nov, oct con datos; sep y ago vacíos → para
    n = len(calls)
    fetch_chunks(FakeIB(), None, "X", "BID", "1 hour", pd.Timestamp("2020-01-01"), pd.Timestamp("2024-01-01", tz="UTC"),
                 pacer=pacer, out_dir=tmp_path, max_empty=2, log=lambda m: None)
    assert len(calls) == n                     # reanuda sin volver a pedir
    df = load_chunks("X", tmp_path)
    assert len(df) == 12 and df.index.is_monotonic_increasing


def test_intraday_permission_error_saves_nothing(tmp_path):
    import pandas as pd
    import pytest

    from qr.broker.history import Pacer
    from qr.broker.intraday import DataPermissionError, fetch_chunks

    class Ev(list):
        def __iadd__(self, f):
            self.append(f)
            return self

    class FakeIB:
        errorEvent = Ev()

        def reqHistoricalData(self, *a, **kw):
            for f in self.errorEvent:
                f(1, 162, "Historical Market Data Service error message:The required market data packages are not subscribed")
            return []

        def sleep(self, s):
            pass

    with pytest.raises(DataPermissionError):
        fetch_chunks(FakeIB(), None, "FX", "BID", "1 hour", pd.Timestamp("2020-01-01"),
                     pd.Timestamp("2024-01-01", tz="UTC"), pacer=Pacer(gap=0, sleep=lambda s: None),
                     out_dir=tmp_path, log=lambda m: None)
    assert not list((tmp_path / "FX").glob("*.parquet"))


def test_dukascopy_decode_roundtrip():
    import lzma
    import struct

    import pandas as pd

    from qr.data.dukascopy import decode

    recs = [(0, 150000, 150100, 149900, 150200, 1.0), (3600, 150100, 150050, 150000, 150150, 2.0)]
    raw = lzma.compress(b"".join(struct.pack(">5if", *r) for r in recs), format=lzma.FORMAT_ALONE)
    df = decode(raw, pd.Timestamp("2020-02-01"), "USDJPY")
    assert df["open"].tolist() == [150.0, 150.1] and df["high"].tolist() == [150.2, 150.15]
    assert df["time"].iloc[1] == pd.Timestamp("2020-02-01 01:00", tz="UTC")
