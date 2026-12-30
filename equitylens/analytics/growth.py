"""Calendar-aligned growth, never positional shifts across missing periods."""

from equitylens.analytics.ratios import NM
from equitylens.analytics.statements import previous

SERIES = ("revenue", "ebitda", "ebit", "profit", "eps", "assets", "equity", "debt", "cfo", "fcf")
SIGNED = {"ebitda", "ebit", "profit", "eps"}


def change(first, last, key, years=None):
    if first is None or last is None:
        return None
    if key in SIGNED:
        if first < 0 < last:
            return "Loss → profit"
        if first > 0 > last:
            return "Profit → loss"
    if first <= 0 or last < 0 or (years and last == 0):
        return NM
    return ((last / first) ** (1 / years if years else 1) - 1) * 100


def growth(book, date):
    result = {}
    windows = {"YoY": 12, "3Y CAGR": 36, "5Y CAGR": 60, "10Y CAGR": 120} if book.annual else {
        "QoQ": 3, "Quarterly YoY": 12}
    for title, months in windows.items():
        start = book.rows.get(previous(date, months), {})
        result[title] = {}
        for key in SERIES:
            if not book.industrial and key in {"ebit", "ebitda", "fcf", "debt"}:
                continue
            result[title][key] = change(start.get(key), book.rows[date].get(key), key,
                                        months // 12 if "CAGR" in title else None)
    return result
