"""Structured research record for local use, with no generative components."""

from equitylens.analytics.health import risks, assess
from equitylens.analytics.ownership import changes
from equitylens.analytics.peers import metrics
from equitylens.analytics.technical import signals


def build(data, book, prices, holdings, origin, feed, peers=(), valuation=None):
    articles, checked, issue = feed
    if book.source.symbol != data.symbol or any(r["symbol"] != data.symbol for r in articles):
        raise ValueError("Listing mismatch")
    if len(holdings) and not holdings.ticker.eq(data.symbol).all():
        raise ValueError("Ownership mismatch")
    day = book.dates[-1] if book.dates else None
    score = assess(book, peers)
    risk = risks(book, prices, holdings, origin, articles, checked)
    flags = [r for r in risk if r["Level"] == "High"]
    technical = {}
    if not prices.empty:
        last = prices.iloc[-1]
        technical = {k: last[k] for k in ["Close", "Price change %", "Volatility %", "RSI", "Relative volume"]}
        technical.update(date=last.name, trend=signals(last)[-1][2])
    owner = {}
    if len(holdings):
        owner = {"source": origin, "date": holdings.index[-1], "latest": holdings.iloc[-1].to_dict(),
                 "change_pp": changes(holdings, 1).iloc[-1][["fpi", "dii", "promoter", "pledged"]].to_dict()}
    return {"symbol": data.symbol, "industry": data.info.get("industry"), "sector": data.info.get("sector"),
            "company": data.info.get("longName"), "business": data.info.get("longBusinessSummary"),
            "fiscal_date": day, "currency": book.source.currency, "basis": book.basis,
            "annual": metrics(book, day) if day is not None else {}, "market": technical,
            "ownership": owner, "news": articles[:5], "news_checked": checked, "news_issue": issue,
            "valuation": valuation, "health": score, "risks": risk, "high": flags,
            "follow_up": [r["Implication"] for r in flags] or ["Check gaps and changes against original company disclosures."]}
