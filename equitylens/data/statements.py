"""Statement retrieval, isolated by exchange-qualified symbol and frequency."""

from dataclasses import dataclass
from datetime import datetime

import pandas as pd
import streamlit as st

from equitylens.data import provider
from equitylens.data.directory import SYMBOL
from equitylens.data.market import IST, matches

METHODS = {"Income": "get_income_stmt", "Balance": "get_balance_sheet", "Cash": "get_cash_flow"}


@dataclass
class Statements:
    symbol: str
    frequency: str
    currency: str
    fetched: datetime
    frames: dict[str, pd.DataFrame]
    errors: tuple[str, ...] = ()
    basis: str = "Unspecified"


@st.cache_data(ttl=21600, max_entries=96, show_spinner=False)
def _fetch(symbol, frequency, currency):
    frames, issues = {}, []
    ticker = provider.yf.Ticker(symbol)
    for statement, method in METHODS.items():
        result, error = provider.request(lambda: getattr(ticker, method)(freq=frequency, pretty=False))
        if error:
            issues.append(f"{statement} · {error}")
            if error == provider.LIMIT:
                break
        elif isinstance(result, pd.DataFrame) and not result.empty:
            frames[statement] = result.copy(deep=True)
        else:
            issues.append(f"{statement} · No {frequency} statement returned.")
    return Statements(symbol, frequency, currency, datetime.now(IST), frames, tuple(issues))


def fetch(snapshot, frequency):
    if frequency not in ("yearly", "quarterly"):
        raise ValueError("Select annual or quarterly statements.")
    currency = snapshot.info.get("financialCurrency")
    if (not SYMBOL.fullmatch(snapshot.symbol) or not matches(snapshot.symbol, snapshot.info)
            or not isinstance(currency, str) or len(currency) != 3 or not currency.isalpha()):
        return Statements(snapshot.symbol, frequency, "", datetime.now(IST), {}, (
            "The listing or financial reporting currency could not be verified. Refresh to retry.",))
    return _fetch(snapshot.symbol, frequency, currency.upper())


def invalidate(symbol):
    """Clear only this listing's cached statement sets for the current user."""
    for frequency in ("yearly", "quarterly"):
        currency = st.session_state.pop(f"reporting_unit_{symbol}_{frequency}", None)
        if currency:
            _fetch.clear(symbol, frequency, currency)
