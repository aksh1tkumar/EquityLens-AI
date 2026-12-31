"""Free, local Yahoo Finance adapter. No provider objects cross into the UI."""

from datetime import datetime
import logging
from pathlib import Path
from time import monotonic

import pandas as pd
import streamlit as st
import yfinance as yf
from yfinance.exceptions import YFRateLimitError

from equitylens.data.directory import SYMBOL, clean_query, listings
from equitylens.data.market import IST, Snapshot, clean_bars, matches

CACHE = Path(__file__).resolve().parents[2] / ".local" / "yf"
yf.set_tz_cache_location(str(CACHE))
yf.config.debug.hide_exceptions = False
logging.getLogger("yfinance").setLevel(logging.CRITICAL)
_pause_until = 0.0
LIMIT = "Yahoo Finance has limited requests. Please wait a few minutes before retrying."
OFFLINE = "Yahoo Finance did not respond. Check the connection or use Demo mode."
MISMATCH = "The listing, exchange or INR currency could not be verified. Data withheld."


def request(fetch):
    """Handle temporary provider failures and rate limits."""
    from time import sleep

    global _pause_until

    if monotonic() < _pause_until:
        return None, LIMIT

    for attempt in range(2):
        try:
            return fetch(), ""

        except Exception as exc:
            error_type = type(exc).__name__
            response = getattr(exc, "response", None)
            status = getattr(response, "status_code", None)

            logging.getLogger(__name__).warning(
                "Yahoo Finance request failed: %s, HTTP %s",
                error_type,
                status,
            )

            if (
                isinstance(exc, YFRateLimitError)
                or status == 429
                or "429" in str(exc)
            ):
                _pause_until = monotonic() + 120
                return None, LIMIT

            if status in (401, 403):
                return None, (
                    "Yahoo Finance denied access to this request."
                )

            transient = (
                status in (500, 502, 503, 504)
                or "timeout" in error_type.lower()
                or "connection" in error_type.lower()
            )

            if transient and attempt == 0:
                sleep(2)
                continue

            return None, OFFLINE

    return None, OFFLINE


@st.cache_data(ttl=6 * 3600, show_spinner=False, max_entries=2)
def featured(code):
    if code not in ("NSI", "BSE"):
        return {}, "Invalid exchange."
    result, error = request(lambda: yf.screen(
        yf.EquityQuery("eq", ["exchange", code]), size=250,
        sortField="intradaymarketcap", sortAsc=False,
    ))
    return listings((result or {}).get("quotes") or []), error


@st.cache_data(ttl=300, max_entries=128, show_spinner=False)
def search(query):
    query = clean_query(query)
    if not query:
        return {}, "Enter a company name or an Indian ticker ending in .NS or .BO."
    hits, error = request(lambda: yf.Search(
        query, max_results=30, news_count=0, lists_count=0, timeout=8,
    ).quotes)
    choices = listings(hits or [], query)
    return choices, error or ("" if choices else "No matching Indian equity. Check the spelling or use its exact .NS or .BO ticker.")


@st.cache_data(ttl=900, show_spinner=False)
def benchmark():
    def load():
        ticker = yf.Ticker("^NSEI")
        raw = ticker.history(period="max", interval="1d", auto_adjust=False, actions=False, timeout=10)
        meta = ticker.history_metadata
        if (meta.get("symbol"), meta.get("instrumentType"), meta.get("currency")) != ("^NSEI", "INDEX", "INR"):
            return pd.DataFrame()
        return clean_bars(raw, datetime.now(IST))
    bars, issue = request(load)
    if bars is None or bars.empty:
        return pd.DataFrame(), issue or "Nifty 50 history unavailable."
    return bars, ""


def history(symbol, intraday):
    ticker = yf.Ticker(symbol)
    raw = ticker.history(
        period="5d" if intraday else "max", interval="5m" if intraday else "1d",
        auto_adjust=False, actions=not intraday, timeout=10,
    )
    if raw is None or raw.empty:
        return pd.DataFrame(), ""
    if not matches(symbol, ticker.history_metadata, history=True):
        return pd.DataFrame(), MISMATCH
    return clean_bars(raw, datetime.now(IST)), ""


@st.cache_data(ttl=180, max_entries=32, show_spinner=False)
def snapshot(symbol: str) -> Snapshot:
    if not SYMBOL.fullmatch(symbol):
        return Snapshot(symbol, datetime.now(IST), warnings=("Invalid ticker.",))
    warnings = []
    frames = []
    for intraday in (False, True):
        response, error = request(lambda: history(symbol, intraday))
        frame, issue = response if response is not None else (pd.DataFrame(), error)
        frames.append(frame)
        if issue:
            warnings.append(issue)
        elif frame.empty:
            warnings.append("Intraday data unavailable." if intraday else "Daily history unavailable.")
    info, error = request(lambda: yf.Ticker(symbol).get_info())
    if not matches(symbol, info):
        warnings.append(error or (MISMATCH if info else "Company details unavailable."))
        info = {}
    if MISMATCH in warnings:
        return Snapshot(symbol, datetime.now(IST), warnings=(MISMATCH,))
    return Snapshot(symbol, datetime.now(IST), info, *frames, tuple(dict.fromkeys(warnings)))
