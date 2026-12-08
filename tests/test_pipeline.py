import pandas as pd

from qr.pipeline.phase1 import run
from tests.test_data import synth  # noqa: E402


def test_phase1_end_to_end(tmp_path):
    def fake_fetch(tickers):
        etf = synth(tickers=("SPY", "TLT"))
        d = pd.date_range("2022-01-03", "2024-06-28")
        btc = pd.DataFrame({"date": d, "ticker": "BTC-USD", "open": 1e4, "high": 1e4,
                            "low": 1e4, "close": 1e4, "adj_close": 1e4, "volume": 1.0})
        return pd.concat([etf, btc], ignore_index=True)

    uni = {"SPY": "equity_us", "TLT": "bond", "BTC-USD": "crypto"}
    rc = run(fake_fetch, tmp_path / "data", tmp_path / "reports", uni,
             holdout_start=pd.Timestamp("2024-01-01"))
    assert rc == 0
    t = pd.read_csv(tmp_path / "reports" / "phase1_buy_and_hold.csv", index_col=0)
    assert set(t.index) == {"SPY", "TLT", "EW_monthly", "BTC-USD"}
    assert pd.Timestamp(t["end"].max()) < pd.Timestamp("2024-01-01")
