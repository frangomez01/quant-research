import numpy as np
import pandas as pd
import pytest

from qr.data import HoldoutError, build_store, load_prices
from qr.data.quality import check_prices

HOLD = pd.Timestamp("2024-01-01")


def synth(tickers=("SPY", "TLT"), start="2022-01-03", end="2024-06-28", seed=0):
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range(start, end)
    rows = []
    for tk in tickers:
        px = 100 * np.exp(np.cumsum(rng.normal(0, 0.01, len(dates))))
        rows.append(pd.DataFrame({"date": dates, "ticker": tk, "open": px, "high": px * 1.01,
                                  "low": px * 0.99, "close": px, "adj_close": px, "volume": 1e6}))
    return pd.concat(rows, ignore_index=True)


def test_clean_data_has_no_issues():
    assert check_prices(synth()) == []


def test_detects_errors():
    df = synth()
    df.loc[5, "adj_close"] = -1
    df = pd.concat([df, df.iloc[[10]]])
    checks = {i.check for i in check_prices(df)}
    assert {"non_positive", "duplicate_date"} <= checks


def test_detects_extreme_return_and_gap():
    df = synth(tickers=("SPY",))
    df.loc[100:, ["open", "high", "low", "close", "adj_close"]] *= 1.5
    df = df.drop(index=range(200, 210))
    checks = {i.check for i in check_prices(df)}
    assert {"extreme_return", "gap"} <= checks


def test_build_store_rejects_errors(tmp_path):
    df = synth()
    df.loc[0, "close"] = 0
    with pytest.raises(ValueError):
        build_store(df, tmp_path, HOLD)


def test_holdout_is_sealed(tmp_path):
    m = build_store(synth(), tmp_path, HOLD)
    assert m["rows_holdout"] > 0
    px = load_prices(data_dir=tmp_path, holdout_start=HOLD)
    assert px.index.max() < HOLD
    with pytest.raises(HoldoutError):
        load_prices(end="2024-03-01", data_dir=tmp_path, holdout_start=HOLD)
    full = load_prices(include_holdout=True, data_dir=tmp_path, holdout_start=HOLD)
    assert full.index.max() >= HOLD


def test_alignment_with_crypto_calendar(tmp_path):
    etf = synth(tickers=("SPY",))
    d = pd.date_range("2022-01-03", "2024-06-28")  # 7 días/semana
    btc = pd.DataFrame({"date": d, "ticker": "BTC-USD", "open": 1e4, "high": 1e4, "low": 1e4,
                        "close": 1e4, "adj_close": 1e4, "volume": 1.0})
    build_store(pd.concat([etf, btc]), tmp_path, HOLD)
    inter = load_prices(["SPY", "BTC-USD"], data_dir=tmp_path, holdout_start=HOLD)
    union = load_prices(["SPY", "BTC-USD"], align="union", data_dir=tmp_path, holdout_start=HOLD)
    assert (inter.index.day_of_week < 5).all() and not inter.isna().any().any()
    assert len(union) > len(inter) and union["SPY"].isna().any()
