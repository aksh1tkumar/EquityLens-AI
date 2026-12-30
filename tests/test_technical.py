"""Synthetic, offline observations for calculation checks only."""

import numpy as np
import pandas as pd
import pytest

from equitylens.analytics.technical import compare, indicators, intraday_vwap, signals, smooth
from equitylens.data.market import IST, clean_bars
from equitylens.ui.technicals import chart, OVERLAYS, PANELS


def daily(n=300):
    x = np.arange(n, dtype=float) + 100
    return pd.DataFrame({"Open": x, "High": x+1, "Low": x-1, "Close": x,
                         "Volume": 100, "Adj Close": x}, index=pd.bdate_range("2022-01-03", periods=n, tz=IST))


def test_warmups_trend_and_momentum():
    result = indicators(daily())
    for col, first in {"SMA 20": 19, "SMA 50": 49, "SMA 100": 99, "SMA 200": 199,
                       "EMA 12": 11, "EMA 26": 25, "ADX": 27, "RSI": 14, "MACD": 25,
                       "Signal": 33, "Histogram": 33, "ATR": 14, "Volatility %": 20,
                       "Relative volume": 20, "%K": 13, "%D": 15, "ROC %": 12,
                       "Golden cross": 200}.items():
        assert result[col].first_valid_index() == result.index[first], col
    last = result.iloc[-1]
    assert last["SMA 200"] == 299.5
    assert last.RSI == pytest.approx(100)
    assert last.MACD == pytest.approx(7)
    assert last.Signal == pytest.approx(7)
    assert last.ATR == pytest.approx(2)
    assert last.ADX == pytest.approx(100)
    assert last["%K"] == pytest.approx(100 * 14/15)
    assert last["Upper band"] == pytest.approx(389.5 + 2*np.arange(20).std())
    assert last["52W high"] == 400
    assert last["From high %"] == pytest.approx(-.25)
    assert signals(last)[-1][2] == "Bullish"
    assert all(r[2] == "Insufficient data" for r in signals(result.iloc[0]))


def test_returns_require_adjustments_and_matched_index():
    stock = daily()
    index = daily()
    growth = np.linspace(-.01, .02, len(stock))
    stock["Adj Close"] = 100 * np.cumprod(1 + 2 * growth)
    index["Adj Close"] = 100 * np.cumprod(1 + growth)
    out = indicators(stock)
    assert out["Volatility %"].iloc[-1] == pytest.approx(np.log1p(2 * growth[-20:]).std(ddof=1)*np.sqrt(252)*100)
    assert out["Maximum drawdown %"].iloc[-1] < 0
    assert out["ROC %"].iloc[-1] == pytest.approx((np.prod(1 + 2 * growth[-12:]) - 1)*100)
    aligned = compare(stock, index.iloc[2:])
    assert aligned.Beta.first_valid_index() == stock.index[254]
    assert aligned.Beta.iloc[-1] == pytest.approx(2)
    assert compare(stock, index.assign(**{"Adj Close": 1})).Beta.isna().all()
    raw = stock.drop(columns="Adj Close")
    assert compare(raw, index).empty
    assert indicators(raw)[["Volatility %", "ROC %", "Drawdown %"]].isna().all().all()
    assert len(chart(out, "Line", OVERLAYS, list(PANELS), aligned).data) >= 25


def test_no_lookahead_levels_and_crosses():
    bars = daily(220)
    bars["High"] = bars.High.astype(float)
    bars.iloc[2, bars.columns.get_loc("High")] = 105.5
    result = indicators(bars)
    assert result["Swing High"].iloc[:4].isna().all()
    assert result["Resistance"].iloc[4] == 105.5
    assert result["Breakout"].iloc[6] == 105.5
    pd.testing.assert_frame_equal(indicators(bars.iloc[:5]), result.iloc[:5])
    prices = daily(230)
    prices["Close"] = 100.
    prices.loc[prices.index[200], "Close"] = 101
    prices.loc[prices.index[201], "Close"] = 98
    signs = indicators(prices)
    assert signs["Golden cross"].iloc[200] and signs["Death cross"].iloc[201]
    assert signs.RSI.iloc[20] == 50


def test_volume_and_missing_observations():
    bars = daily(30)
    bars.loc[bars.index[-1], "Volume"] = 300
    last = indicators(bars).iloc[-1]
    assert last.OBV == 3100
    assert last["Relative volume"] == 3 and last.Pressure == 0
    assert last["Volume trend %"] == pytest.approx(40)
    bars.loc[bars.index[20], ["Volume", "Adj Close"]] = [-1, 0]
    cleaned = clean_bars(bars, bars.index[-1])
    assert cleaned.iloc[20][["Volume", "Adj Close"]].isna().all()
    assert pd.isna(indicators(cleaned).OBV.iloc[-1])
    seeded = smooth(pd.Series([1, 3, 4, np.nan, 4, 6]), 2)
    assert seeded.iloc[3:5].isna().all() and seeded.iloc[5] == 5
    assert indicators(pd.DataFrame()).empty


def test_vwap_rejects_late_start_gaps_and_zero_denominator():
    bars = daily(3)
    bars.index = pd.date_range("2025-01-01 09:15", periods=3, freq="5min", tz=IST)
    bars["Volume"] = [0, 100, 300]
    result = intraday_vwap(bars)
    assert pd.isna(result.iloc[0]) and result.iloc[-1] == pytest.approx(101.75)
    assert intraday_vwap(bars.iloc[1:]).empty
    assert intraday_vwap(bars.iloc[::2]).empty


def test_hand_calculated_peak_to_trough_and_rsi():
    bars = daily(15)
    bars["Adj Close"] = [100, 120, 90, 130, 104] + [120]*10
    bars["Close"] = [100, 102, 101, 103, 102, 104, 103, 105, 104, 106, 105, 107, 106, 108, 107]
    result = indicators(bars)
    assert result["Maximum drawdown %"].iloc[-1] == pytest.approx(-25)
    assert result.RSI.iloc[-1] == pytest.approx(100*14/21)
