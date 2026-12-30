"""Synthetic fixtures exercise unit conversions, market dates and chart behaviour."""

from datetime import datetime

import pandas as pd
import pytest

from equitylens.data.market import IST, Snapshot, clean_bars, price_return, ranges
from equitylens.ui.chart import figure
from equitylens.ui.formatting import NA, compact, indian, metrics, money

NOW = datetime(2026, 1, 2, 16, tzinfo=IST)


def bars(index):
    return pd.DataFrame({"Open": 100, "High": 110, "Low": 90, "Close": 105, "Volume": 1000}, index=index)


def test_indian_formatting():
    assert indian(12345678.9) == "1,23,45,678.90"
    assert compact(150000) == "1.50 lakh"
    assert compact(12500000, True) == "₹1.25 Cr"
    assert compact(1250000000000, True) == "₹1.25 lakh Cr"
    assert money(0) == "₹0.00"
    assert money(float("nan")) == NA
    assert compact(-3) == NA


def test_provider_units_are_field_specific():
    result = metrics(dict(debtToEquity=9.83, returnOnEquity=.4557, trailingAnnualDividendYield=.0267,
                          dividendYield=1.93, trailingPE=15, trailingEps=-2, financialCurrency="INR"))
    assert result["ROE (TTM)"] == "45.57%"
    assert result["Debt / equity (MRQ)"] == "0.098×"
    assert result["Div. yield (TTM)"] == "2.67%"
    assert result["EPS (TTM)"] == "₹−2.00"
    assert metrics({"returnOnEquity": 1.2})["ROE (TTM)"] == "120.00%"
    assert metrics({"debtToEquity": .5})["Debt / equity (MRQ)"] == "0.005×"
    assert set(metrics({"trailingEps": 10, "financialCurrency": "USD", "dividendYield": 1.93}).values()) == {NA}


def test_partial_or_invalid_data():
    df = bars(pd.date_range("2025-12-29", periods=6, tz=IST))
    df.iloc[0, 3] = -10
    df.iloc[1, 1] = 80
    df.iloc[2, 4] = -1
    cleaned = clean_bars(pd.concat([df, df]), NOW)
    assert len(cleaned) == 4
    assert pd.isna(cleaned.iloc[0].High)
    assert pd.isna(cleaned.iloc[1].Volume)
    assert Snapshot("TEST.NS", NOW).quote() == {}


def test_quote_change_and_stale_quote_fallback():
    df = bars(pd.date_range("2026-01-01", periods=2, tz=IST))
    df.iloc[0, 3] = 100
    info = dict(regularMarketTime=NOW.timestamp(), regularMarketPreviousClose=100, regularMarketPrice=108)
    snap = Snapshot("TEST.NS", NOW, info, df)
    assert snap.quote()["percent"] == pytest.approx(8)
    assert snap.quote()["change"] == 8
    info.update(regularMarketTime=NOW.timestamp() - 86400)
    assert snap.quote()["price"] == 105
    assert snap.quote()["percent"] == 5
    assert not snap.quote()["timed"]


def test_periods_and_charts():
    daily = bars(pd.bdate_range("2019-12-01", "2026-01-02", tz=IST))
    intra = bars(pd.date_range("2026-01-02 09:15", periods=3, freq="5min", tz=IST))
    snap = Snapshot("TEST.NS", NOW, daily=daily, intraday=intra)
    periods = ranges(snap)
    assert list(periods) == ["1D", "1W", "1M", "3M", "6M", "1Y", "3Y", "5Y", "Max"]
    for label, frame in periods.items():
        for style in ("Line", "Candles"):
            fig = figure(frame, label, style)
            assert fig.data[0].type == ("scatter" if style == "Line" else "candlestick")
            assert len(fig.data[0].x) == len(frame)
            assert fig.data[1].type == "bar"
    snap.daily = daily.tail(15)
    assert list(ranges(snap)) == ["1D", "1W", "Max"]
    snap.intraday = intra.shift(-1, freq="D")
    assert list(ranges(snap)) == ["1W", "Max"]
    short = daily.tail(2).copy()
    short.iloc[0, 3] = 100
    assert price_return(short) == pytest.approx(5.0)
