"""Provider boundary checks with no actual Yahoo requests."""

from types import SimpleNamespace

import pandas as pd
import pytest
from yfinance.exceptions import YFRateLimitError

from equitylens.data import provider
from equitylens.data.directory import clean_query, listings
from equitylens.data.market import IST, matches, ranges


@pytest.fixture(autouse=True)
def isolated(monkeypatch):
    provider.snapshot.clear()
    provider.search.clear()
    provider.featured.clear()
    monkeypatch.setattr(provider, "_pause_until", 0)
    yield
    provider.snapshot.clear()
    provider.search.clear()
    provider.featured.clear()


@pytest.mark.parametrize("query", ["", "    ", "TCS.L", "NSE:TCS", "<bad>", "../TCS.NS", "a"*100])
def test_invalid_inputs(query):
    assert not clean_query(query)
    assert not provider.search(query)[0]
    assert provider.snapshot(query).warnings


def test_name_search_and_exchange_filter(monkeypatch):
    quotes = [dict(symbol="OTHER.NS", exchange="NSI", shortname="Other", quoteType="EQUITY"),
              dict(symbol="OTHER.BO", exchange="BSE", shortname="Other", quoteType="EQUITY"),
              dict(symbol="OTHER.NS", exchange="BSE", shortname="Mismatch", quoteType="EQUITY"),
              dict(symbol="OTHER", exchange="NMS", shortname="US", quoteType="EQUITY"),
              dict(symbol="FUND.BO", exchange="BSE", shortname="Fund", quoteType="ETF")]
    calls = []
    def fake_search(query, **kwargs):
        calls.append(query)
        return SimpleNamespace(quotes=quotes)
    monkeypatch.setattr(provider.yf, "Search", fake_search)
    assert list(provider.search("Other")[0]) == ["OTHER.NS", "OTHER.BO"]
    assert provider.search("Other")[1] == ""
    assert calls == ["Other"]
    assert listings(quotes, "other.bo") == {"OTHER.BO": "Other"}
    assert listings(quotes, "WRONG.NS") == {}
    assert clean_query("M&M.NS") == "M&M.NS"


def test_network_failure(monkeypatch):
    def unavailable(symbol):
        raise TimeoutError("Private server diagnostic")
    monkeypatch.setattr(provider.yf, "Ticker", unavailable)
    result = provider.snapshot("TEST.NS")
    assert result.warnings == (provider.OFFLINE,)
    assert result.quote() == {} and not ranges(result)


def test_rate_limit_pauses_subsequent_calls(monkeypatch):
    calls = []
    def limited(symbol):
        calls.append(symbol)
        raise YFRateLimitError()
    monkeypatch.setattr(provider.yf, "Ticker", limited)
    assert provider.LIMIT in provider.snapshot("TEST.NS").warnings
    assert provider.LIMIT in provider.snapshot("TEST.BO").warnings
    assert len(calls) == 1


def test_snapshot_cache_and_mismatched_response(monkeypatch):
    calls = []
    class Ticker:
        def __init__(self, symbol):
            self.symbol = symbol
            self.history_metadata = dict(symbol=symbol, currency="INR", instrumentType="EQUITY",
                                         exchangeName="NSI" if symbol.endswith(".NS") else "BSE")

        def history(self, **kwargs):
            return pd.DataFrame({"Close": [1, 2]}, index=pd.date_range("2020-01-01", periods=2, tz=IST))

        def get_info(self):
            calls.append(self.symbol)
            return dict(symbol="TEST.NS", exchange="NSI", currency="INR", quoteType="EQUITY")
    monkeypatch.setattr(provider.yf, "Ticker", Ticker)
    assert len(provider.snapshot("TEST.NS").daily) == 2
    assert provider.snapshot("TEST.NS").info["symbol"] == "TEST.NS"
    other = provider.snapshot("TEST.BO")
    assert not other.info and other.daily.empty
    assert provider.MISMATCH in other.warnings
    assert calls == ["TEST.NS", "TEST.BO"]
    assert not matches("TEST.NS", {"symbol": "TEST.NS", "quoteType": "EQUITY",
                                   "exchange": "NSI", "currency": "USD"})
