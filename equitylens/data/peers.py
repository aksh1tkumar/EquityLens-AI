"""Same-exchange, industry-filtered candidates. Validate metadata again after selection."""

import streamlit as st

from equitylens.data import provider
from equitylens.data.directory import YAHOO_CODES, SYMBOL


@st.cache_data(ttl=21600, max_entries=64, show_spinner=False)
def suggestions(symbol, industry):
    if not industry or not SYMBOL.fullmatch(symbol):
        return [], "Industry unavailable. Choose peers manually."
    q = provider.yf.EquityQuery
    result, issue = provider.request(lambda: provider.yf.screen(
        q("and", [q("eq", ["exchange", YAHOO_CODES[symbol[-2:]]]), q("eq", ["industry", industry])]),
        size=15, sortField="intradaymarketcap", sortAsc=False))
    symbols = [v.get("symbol", "") for v in (result or {}).get("quotes", [])]
    return [s for s in symbols if isinstance(s, str) and SYMBOL.fullmatch(s)
            and s[-2:] == symbol[-2:] and s != symbol], issue
