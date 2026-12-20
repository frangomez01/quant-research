import pandas as pd

from qr.studies.e001_buy_and_hold import run
from qr.studies.e002_engine import run as run2
from qr.studies.e003_validation import run as run3
from tests.test_data import synth  # noqa: E402


def test_e001_e003_end_to_end(tmp_path):
    def fake_fetch(tickers):
        etf = synth(tickers=("SPY", "TLT"))
        d = pd.date_range("2022-01-03", "2024-06-28")
        btc = pd.DataFrame({"date": d, "ticker": "BTC-USD", "open": 1e4, "high": 1e4,
                            "low": 1e4, "close": 1e4, "adj_close": 1e4, "volume": 1.0})
        return pd.concat([etf, btc], ignore_index=True)

    uni = {"SPY": "equity_us", "TLT": "bond", "BTC-USD": "crypto"}
    def fake_rf():
        return pd.Series(0.02, index=pd.bdate_range("2022-01-03", "2024-06-28"))

    rc = run(fake_fetch, tmp_path / "data", tmp_path / "reports", uni, fake_rf,
             holdout_start=pd.Timestamp("2024-01-01"))
    assert rc == 0
    t = pd.read_csv(tmp_path / "reports" / "e001_buy_and_hold.csv", index_col=0)
    assert set(t.index) == {"SPY", "TLT", "EW_monthly", "BTC-USD"}
    assert pd.Timestamp(t["end"].max()) < pd.Timestamp("2024-01-01")
    assert run2(tmp_path / "data", tmp_path / "reports", {"SPY": "equity_us", "TLT": "bond"},
                holdout_start=pd.Timestamp("2024-01-01")) == 0
    t2 = pd.read_csv(tmp_path / "reports" / "e002_engine.csv", index_col=0)
    assert t2.loc["EW diario", "turnover_annual"] > t2.loc["EW mensual", "turnover_annual"]
    assert t2.loc["EW diario, costes x0", "cost_drag_annual"] == 0
    assert run3(tmp_path / "data", tmp_path / "reports", {"SPY": "equity_us", "TLT": "bond"},
                n_boot=100, n_null=50, holdout_start=pd.Timestamp("2024-01-01")) == 0
    assert (tmp_path / "reports" / "e003_validation.json").exists()


def test_e004_e005_end_to_end(tmp_path):
    from qr.data import build_rf_store, build_store
    from qr.studies.e004_baselines import run as run4
    tick = ("SPY", "TLT", "GLD")
    df = synth(tickers=tick, start="2012-01-02", end="2024-06-28", seed=3)
    build_store(df, tmp_path / "data")
    build_rf_store(pd.Series(0.01, index=pd.bdate_range("2012-01-02", "2024-06-28")), tmp_path / "data")
    uni = {"SPY": "equity_us", "TLT": "bond", "GLD": "commodity"}
    assert run4(tmp_path / "data", tmp_path / "reports", uni, train_years=3, test_years=1,
                n_boot=100, n_null=50) == 0
    t = pd.read_csv(tmp_path / "reports" / "e004_baselines.csv", index_col=0)
    assert list(t.index) == ["4a_vol_target", "4b_tsmom", "4c_sma"]
    assert pd.Timestamp(t["oos"].str[-7:].max()) < pd.Timestamp("2024-01-01")
    from qr.studies.e005_defensive_portfolio import run as run5
    assert run5(tmp_path / "data", tmp_path / "reports", uni, n_boot=100) == 0
    assert (tmp_path / "reports" / "e005_defensive_portfolio.json").exists()
