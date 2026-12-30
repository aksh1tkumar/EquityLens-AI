"""Bounded local news feeds and a corporate events calendar."""

from datetime import date, datetime, timedelta
from email.utils import parsedate_to_datetime
from html import unescape
import re
from urllib.request import urlopen

from defusedxml import ElementTree
import streamlit as st

from equitylens.analytics.news import select
from equitylens.data import provider
from equitylens.data.directory import SYMBOL
from equitylens.data.market import IST

TCS_BOARD = "https://www.tcs.com/content/dam/tcs/pdf/discover-tcs/investor-relations/corporate-actions/2026-27/board-meeting-financial-results-q3-2026-27.pdf"
TCS_AGM = "https://www.tcs.com/investor-relations/events/tcs-thirty-first-agm"


def brief(value):
    words = re.sub("<[^>]+>", "", unescape(str(value or ""))).split()
    return " ".join(words[:20]) + ("…" if len(words) > 20 else "")


def yahoo(rows):
    output = []
    for row in rows if isinstance(rows, list) else []:
        try:
            item = row["content"]
            dt = datetime.fromisoformat(item["pubDate"])
            if dt.tzinfo and item.get("contentType") in ("STORY", "ARTICLE", None):
                output.append(dict(time=dt.astimezone(IST), title=item["title"].strip(),
                                   link=item["canonicalUrl"]["url"], publisher=item["provider"]["displayName"],
                                   summary=brief(item.get("summary"))))
        except (AttributeError, TypeError, KeyError, ValueError):
            continue
    return output


@st.cache_data(ttl=3600, show_spinner=False)
def issuer_rss():
    try:
        with urlopen("https://www.infosys.com/media.xml?soc=rssmed", timeout=6) as response:
            raw = response.read(1_000_001)
        if len(raw) > 1_000_000:
            raise ValueError
        rows = []
        for item in ElementTree.fromstring(raw, forbid_dtd=True).findall(".//item")[:40]:
            try:
                dt = parsedate_to_datetime(item.findtext("pubDate") or "")
                if dt.tzinfo:
                    rows.append(dict(title=item.findtext("title") or "", link=item.findtext("link") or "",
                                     publisher="Infosys newsroom", time=dt.astimezone(IST), issuer=True,
                                     summary=brief(item.findtext("description"))))
            except (ValueError, TypeError):
                continue
        return rows
    except Exception:
        return []


@st.cache_data(ttl=900, max_entries=64, show_spinner=False)
def feed(symbol, name):
    now = datetime.now(IST)
    if not SYMBOL.fullmatch(symbol):
        return [], now, "Invalid ticker."
    response, issue = provider.request(lambda: provider.yf.Ticker(symbol).get_news(count=40))
    rows = yahoo(response)
    if symbol in ("INFY.NS", "INFY.BO"):
        rss = issuer_rss()
        if not rss:
            issue = (issue + " Infosys RSS unavailable.").strip()
        rows = rss + rows
    return select(rows, symbol, name, now), now, issue


@st.cache_data(ttl=21600, max_entries=64, show_spinner=False)
def calendar(symbol):
    if not SYMBOL.fullmatch(symbol):
        return {}, "Invalid ticker."
    values, issue = provider.request(lambda: provider.yf.Ticker(symbol).calendar)
    return (values if isinstance(values, dict) else {}), issue


def events(data, calendar_data):
    output = []
    today = data.fetched.date()
    yahoo_url = f"https://finance.yahoo.com/quote/{data.symbol}/"
    if data.symbol in ("TCS.NS", "TCS.BO"):
        output += [(date(2027, 1, 12), "Board meeting · Q3 results", "Issuer scheduled", TCS_BOARD),
                   (date(2026, 6, 9), "Annual general meeting", "Issuer confirmed", TCS_AGM)]
    for key in ("Earnings Date", "Dividend Date", "Ex-Dividend Date", "Board Meeting",
                "Annual General Meeting", "Buyback", "Bonus Issue", "Stock Split"):
        dates = calendar_data.get(key)
        for day in dates if isinstance(dates, list) else [dates]:
            if isinstance(day, datetime):
                day = day.date()
            if not isinstance(day, date):
                continue
            if key == "Earnings Date" and any(x[0] == day and x[3] == TCS_BOARD for x in output):
                continue
            status = "Provider reported" if day <= today else "Provider schedule · verify"
            if key == "Earnings Date" and calendar_data.get("Is Earnings Date Estimate") is not False:
                status = "Estimated window" if isinstance(dates, list) and len(dates)>1 else "Estimated"
            output.append((day, key, status, yahoo_url))
    for key, label in (("Stock Splits", "Split factor"), ("Dividends", "Ex-dividend · INR")):
        if key in data.daily:
            for stamp, val in data.daily[key].dropna().items():
                if val > 0 and stamp.date() >= today - timedelta(days=730):
                    if key == "Dividends" and any(x[:2] == (stamp.date(), "Ex-Dividend Date") for x in output):
                        continue
                    output.append((stamp.date(), f"{label} · {val:g}", "Historical provider action", yahoo_url))
    return sorted(set(output), reverse=True)
