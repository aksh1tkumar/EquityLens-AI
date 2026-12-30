"""Validated, in-memory report inputs and unit-aware table definitions."""

from datetime import datetime
import re

import pandas as pd

from equitylens.ai.research import sections
from equitylens.analytics.evidence import sources
from equitylens.analytics.ownership import LABELS as STAKES, changes
from equitylens.analytics.statements import LABELS, PER_SHARE, COUNTS, PERCENT, SCHEMA
from equitylens.data.directory import exchange, SYMBOL
from equitylens.data.market import IST, number, matches

BRAND = "EquityLens AI"
TAG = "AI-Powered Equity Research & Market Intelligence"
BY = "Developed by Akshit Kumar"
NA = "Unavailable"
METHODS = [
    "Personal educational research only. Verify issuer filings before making decisions. No personalised advice or guarantee.",
    "Yahoo Finance via yfinance can be delayed, incomplete or restated. Unspecified scope does not establish consolidation.",
    "Annual figures use the stated reporting currency. ₹ crore means 10 million INR. Per-share amounts stay in currency units.",
    "Blank cells and dashes indicate missing or unsuitable evidence. A reported zero remains zero.",
    "Price returns compare unadjusted-for-dividends closes. Volatility uses 20 adjusted log returns annualised by √252.",
    "Benchmark returns use common adjusted closes versus the Nifty 50 price index. Dividend treatment may differ.",
    "ROE uses ordinary income over average shareholder equity. ROCE uses EBIT over average assets less current liabilities.",
    "Growth compares exact prior periods. FCF is operating cash plus signed capex. Historical multiples use fiscal closes.",
    "Experimental industrial health requires 80% coverage and half of every category. Five groups contribute 20 points each.",
    "Risk screens are review prompts. Missing evidence cannot establish low risk. Keyword sentiment can misclassify headlines.",
    "FPI and DII are subsets of public ownership. Percentage changes alone cannot identify trades. Imports are unverified.",
    "Peer multiples require matched industry, period, scope label, currency and fiscal quote date. Single peers are weak evidence.",
    "DCF is an INR industrial estimate at the fiscal base. FCFF equals EBIT after tax plus D&A less capex and change in operating WC.",
    "Terminal value equals year-five FCFF × (1 + terminal growth) / (WACC − terminal growth). WACC must exceed terminal growth.",
    "Equity equals enterprise value plus excess cash and other assets less debt and claims. Quote gaps span different dates.",
    "See the in-app Methodology guides for definitions, screening thresholds, data access and limitations.",
]


def clean(value):
    return re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", "", str(value)).strip()


def prepare(r, brief=None, generated=None, label=""):
    b = r["book"]
    sym = r["symbol"]
    if (not SYMBOL.fullmatch(sym) or sym != b.source.symbol or sym != r["data"].symbol or
            not matches(sym, r["data"].info) or not b.annual or any(v["symbol"] != sym for v in r["articles"])
            or (len(r["holdings"]) and not r["holdings"].ticker.eq(sym).all())):
        raise ValueError("Verified company data is required for export.")
    if r["model"] and (not b.industrial or b.source.currency != "INR"):
        raise ValueError("Unsupported model.")
    if not brief or not brief.get("full") or brief["version"] != r["id"]:
        brief = None
    written = sections(r)
    from equitylens.analytics.validation import validate
    checks = validate(b)
    reconciliation = [f"{sum(x.status=='Within tolerance' for x in checks)} checks within tolerance. "
                      f"{sum(x.status=='Incomplete' for x in checks)} incomplete."]
    reconciliation += [f"{x.date.date()} · {x.name} · Source difference. Review filing before reliance."
                       for x in checks if x.status == "Source difference"]
    notes = sources(r) + r["notices"] + reconciliation
    if b.basis=="Unspecified":
        notes.append("Accounting basis unconfirmed. The provider did not supply consistent explicit group or standalone labels. Review the issuer filing.")
    for ticker,peer in r["peers"].items():
        notes.append(f"{ticker} · {peer.get('Issuer',ticker)} · Yahoo Finance · matched fiscal close and currency. Verify issuer reporting basis.")
    notes.append(f"https://finance.yahoo.com/quote/{sym}/")
    if len(r["holdings"]):
        notes.extend(str(d.date()) + " · " + str(v) for d,v in r["holdings"].source.items())
    return r | dict(reconciliation=reconciliation, generated=generated or datetime.now(IST), label=label, brief=brief, written=written,
                    references=notes, exchange=exchange(sym), name=r["company"] or r["data"].info.get("shortName") or sym,
                    unit=b.unit if b.source.currency else NA, fy=str(b.dates[-1].date()) if b.dates else NA)


def filename(r, ext):
    kind = "Research_Report"
    code = r["symbol"].split(".")[0]
    if ext=="xlsx":
        return f"{code}_EquityLens_Dashboard.xlsx"
    return f"{code}_EquityLens_{kind}_{r['generated']:%Y-%m-%d}.{ext}"


def series(r, group):
    """Return rows of key, title, unit, values in display units and calculation source."""
    b = r["book"]
    if not b.dates:
        return
    if group in SCHEMA:
        keys = list(SCHEMA[group])
        if group == "Cash" and b.industrial:
            keys.append("fcf")
        for k in keys:
            unit, factor = b.unit, b.scale
            if k in PER_SHARE:
                unit, factor = b.source.currency, 1
            elif k in COUNTS:
                unit, factor = "million shares", 1e6
            elif k in PERCENT:
                unit, factor = "%", 1
            values = [b.rows[d][k]/factor if k in b.rows[d] else None for d in b.dates]
            if any(v is not None for v in values):
                yield k, LABELS[k], unit, values, b.origins.get((b.dates[-1], k), "Annual statement")
    elif group == "Ratios":
        for k, metric in r["ratios"][b.dates[-1]].items():
            factor = b.scale if metric.unit == b.unit else 1
            values = [number(r["ratios"][d][k].value) for d in b.dates]
            yield k, k, metric.unit, [v/factor if v is not None else None for v in values], metric.formula
    else:
        for window, measures in r["growth"][b.dates[-1]].items():
            for k in measures:
                values = [r["growth"][d][window][k] for d in b.dates]
                yield window+k, LABELS[k] + " · " + window, "%", values, "Exact period " + window


def technical_rows(r):
    out = [(k + " price return", v, "%") for k,v in r["returns"].items()]
    for k in ("Close", "Volume", "RSI", "SMA 20", "SMA 50", "SMA 200", "MACD", "Signal", "ADX",
              "ATR", "Relative volume", "Volatility %", "Maximum drawdown %", "Pressure"):
        unit = {"Volume":"shares", "RSI":"index", "ADX":"index", "Relative volume":"×",
                "Pressure":"estimate"}.get(k, "%" if "%" in k else "INR")
        out.append((k, number(r["indicators"].get(k)), unit))
    pair = r["benchmark"]
    if not pair.empty:
        aligned = pair[["Stock", "Nifty 50"]].dropna().tail(253)
        if len(aligned) > 1:
            period = f"{aligned.index[0]:%d %b %y} – {aligned.index[-1]:%d %b %y}"
            for k in aligned:
                out.append((k + " · " + period, (aligned[k].iloc[-1]/aligned[k].iloc[0]-1)*100, "%"))
            out.append(("Beta · 252 paired returns", number(pair.Beta.get(r["market"].get("date"))), "×"))
    return out


def owner_rows(r):
    frame = r["holdings"]
    if len(frame):
        delta = changes(frame, 1)
        for d, row in frame.iterrows():
            yield [str(d.date())] + [number(row[k]) for k in STAKES] + [
                number(delta.loc[d, k]) for k in ("promoter", "fpi", "dii")]


def price_stamp(r):
    quote = r["quote"]
    if not quote:
        return NA
    return quote["time"].strftime("%d %b %Y %H:%M IST" if quote.get("timed") else "%d %b %Y close")


def pretty(v):
    if isinstance(v, str):
        return v
    if v is None or pd.isna(v):
        return "—"
    return f"{v:,.2f}" if number(v) is not None else clean(v)
