import pandas as pd

from qr.pipeline.phase1 import run
from qr.pipeline.phase2 import run as run2
from qr.pipeline.phase3 import run as run3
from tests.test_data import synth  # noqa: E402


def test_phase1_end_to_end(tmp_path):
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
    t = pd.read_csv(tmp_path / "reports" / "phase1_buy_and_hold.csv", index_col=0)
    assert set(t.index) == {"SPY", "TLT", "EW_monthly", "BTC-USD"}
    assert pd.Timestamp(t["end"].max()) < pd.Timestamp("2024-01-01")
    assert run2(tmp_path / "data", tmp_path / "reports", {"SPY": "equity_us", "TLT": "bond"},
                holdout_start=pd.Timestamp("2024-01-01")) == 0
    t2 = pd.read_csv(tmp_path / "reports" / "phase2_engine.csv", index_col=0)
    assert t2.loc["EW diario", "turnover_annual"] > t2.loc["EW mensual", "turnover_annual"]
    assert t2.loc["EW diario, costes x0", "cost_drag_annual"] == 0
    assert run3(tmp_path / "data", tmp_path / "reports", {"SPY": "equity_us", "TLT": "bond"},
                n_boot=100, n_null=50, holdout_start=pd.Timestamp("2024-01-01")) == 0
    assert (tmp_path / "reports" / "phase3_validation.json").exists()
