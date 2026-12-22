"""Tests de qr.positioning.f13 ([028]): parseo, altas/aumentos y fechas de presentación."""
import numpy as np
import pandas as pd

from qr.positioning.f13 import (
    actions,
    dedupe_filings,
    momentum_targets,
    parse_infotable,
    signal_panel,
)

XML = """<?xml version="1.0" encoding="UTF-8"?>
<informationTable xmlns="http://www.sec.gov/edgar/document/thirteenf/informationtable">
  <infoTable><nameOfIssuer>APPLE INC</nameOfIssuer><titleOfClass>COM</titleOfClass><cusip>037833100</cusip>
    <value>1000</value><shrsOrPrnAmt><sshPrnamt>100</sshPrnamt><sshPrnamtType>SH</sshPrnamtType></shrsOrPrnAmt></infoTable>
  <infoTable><nameOfIssuer>APPLE INC</nameOfIssuer><titleOfClass>COM</titleOfClass><cusip>037833100</cusip>
    <value>500</value><shrsOrPrnAmt><sshPrnamt>50</sshPrnamt><sshPrnamtType>SH</sshPrnamtType></shrsOrPrnAmt></infoTable>
  <infoTable><nameOfIssuer>APPLE INC</nameOfIssuer><titleOfClass>CALL</titleOfClass><cusip>037833100</cusip>
    <value>9</value><shrsOrPrnAmt><sshPrnamt>999</sshPrnamt><sshPrnamtType>SH</sshPrnamtType></shrsOrPrnAmt><putCall>Call</putCall></infoTable>
  <infoTable><nameOfIssuer>SOME BOND</nameOfIssuer><titleOfClass>NOTE</titleOfClass><cusip>000000AA1</cusip>
    <value>9</value><shrsOrPrnAmt><sshPrnamt>5</sshPrnamt><sshPrnamtType>PRN</sshPrnamtType></shrsOrPrnAmt></infoTable>
</informationTable>"""


def test_parse_infotable_sums_lines_and_skips_options_and_bonds():
    df = parse_infotable(XML)
    assert list(df["cusip"]) == ["037833100"]
    assert df["shares"].iloc[0] == 150


def _holdings():
    d1, d2, d3 = pd.Timestamp("2015-02-14"), pd.Timestamp("2015-05-15"), pd.Timestamp("2015-08-14")
    rows = [
        ("F1", d1, "AAA", 100), ("F1", d1, "BBB", 100),
        ("F1", d2, "AAA", 100), ("F1", d2, "BBB", 200), ("F1", d2, "CCC", 10),  # BBB aumento, CCC alta
        ("F1", d3, "AAA", 120),  # BBB y CCC salen; AAA +20% no cuenta
        ("F2", d2, "DDD", 5),  # primer 13F de F2: sin acciones
    ]
    h = pd.DataFrame(rows, columns=["fondo", "filing_date", "ticker", "shares"])
    h["report_date"] = h["filing_date"] - pd.Timedelta(days=45)
    return h


def test_actions_new_and_increase():
    a = actions(_holdings())
    got = {(r.ticker, r.accion) for r in a.itertuples()}
    assert got == {("BBB", "aumento"), ("CCC", "alta")}
    assert (a["fondo"] == "F1").all()


def test_signal_uses_filing_date_not_quarter_end():
    h = _holdings()
    a = actions(h)
    dates = pd.DatetimeIndex(["2015-03-31", "2015-05-14", "2015-05-29", "2015-08-31"])
    S, U = signal_panel(h, a, dates)
    # el 13F de mayo se presenta el 15: el 14 todavía no se conoce
    assert S.loc["2015-05-14"].sum() == 0
    assert S.loc["2015-05-29", "BBB"] == 1 and S.loc["2015-05-29", "CCC"] == 1
    assert U.loc["2015-05-29", "DDD"] and not U.loc["2015-05-14", "DDD"]
    # en agosto el último 13F de F1 no tiene acciones nuevas
    assert S.loc["2015-08-31"].sum() == 0
    assert not U.loc["2015-08-31", "CCC"]


def test_momentum_targets_filter_and_timing():
    idx = pd.bdate_range("2014-01-01", "2016-12-31")
    rng = np.random.default_rng(0)
    cols = ["AAA", "BBB", "CCC", "DDD"]
    drift = np.array([0.002, 0.001, 0.0, -0.001])
    px = pd.DataFrame(100 * np.exp(np.cumsum(drift + 0.001 * rng.standard_normal((len(idx), 4)), axis=0)),
                      index=idx, columns=cols)
    me = px.index.to_series().groupby(px.index.to_period("M")).max()
    U = pd.DataFrame(True, index=pd.DatetimeIndex(me.values), columns=cols)
    S = pd.DataFrame(0.0, index=U.index, columns=cols)
    S["CCC"] = 1.0
    base = momentum_targets(px, U, None, top=2)
    filt = momentum_targets(px, U, S, top=2)
    row_b = base.dropna(how="all").iloc[-1]
    row_f = filt.dropna(how="all").iloc[-1]
    assert set(row_b[row_b > 0].index) == {"AAA", "BBB"}
    assert set(row_f[row_f > 0].index) == {"CCC"} and row_f["CCC"] == 1.0
    # sin 13F conocidos antes de la fecha no hay posición
    assert base.loc[: U.index[0]].dropna(how="all").empty


def test_dedupe_filings_keeps_first_per_quarter():
    f = pd.DataFrame({"fondo": ["R", "R", "R"], "cik": [1, 2, 2],
                      "report_date": ["2018-03-31", "2018-03-31", "2018-06-30"],
                      "filing_date": ["2018-05-15", "2018-05-15", "2018-08-14"]})
    d = dedupe_filings(f)
    assert len(d) == 2 and d.iloc[0]["cik"] == 1


def test_actions_ignores_cusip_change_of_same_issuer():
    h = pd.DataFrame({
        "fondo": ["F"] * 4,
        "filing_date": pd.to_datetime(["2020-02-14", "2020-02-14", "2020-05-15", "2020-05-15"]),
        "cusip": ["111111AA1", "222222AA2", "111111BB9", "333333AA3"],
        "issuer": ["OLDCO INC", "OTHER CORP", "OLDCO INC NEW", "NEWCO"],
        "ticker": [None, "OTH", "OLD", "NEW"],
        "shares": [100.0, 50.0, 100.0, 10.0],
    })
    a = actions(h)
    assert set(a.loc[a["accion"] == "alta", "ticker"]) == {"NEW"}


def test_ticker_ok_rejects_foreign_and_suffixed():
    from qr.positioning.f13 import ticker_ok
    h = pd.DataFrame({"ticker": ["BRK/B", "ABMDEUR", "TG7", "AAPL", None],
                      "sec_type": ["Common Stock"] * 3 + ["Common Stock", "Common Stock"]})
    t = ticker_ok(h)
    assert t.iloc[0] == "BRK-B" and t.iloc[3] == "AAPL"
    assert t.iloc[[1, 2, 4]].isna().all()
