"""Indian equity identifiers, offline suggestions and provider search filtering."""

import re

SEED = {
    "TCS": "Tata Consultancy Services",
    "ASIANPAINT": "Asian Paints",
    "AXISBANK": "Axis Bank",
    "BAJFINANCE": "Bajaj Finance",
    "BHARTIARTL": "Bharti Airtel",
    "HCLTECH": "HCL Technologies",
    "HDFCBANK": "HDFC Bank",
    "HINDUNILVR": "Hindustan Unilever",
    "ICICIBANK": "ICICI Bank",
    "INFY": "Infosys",
    "ITC": "ITC",
    "LT": "Larsen & Toubro",
    "MARUTI": "Maruti Suzuki India",
    "RELIANCE": "Reliance Industries",
    "SBIN": "State Bank of India",
    "SUNPHARMA": "Sun Pharmaceutical Industries",
    "TATASTEEL": "Tata Steel",
    "TITAN": "Titan Company",
    "WIPRO": "Wipro",
    "SWIGGY": "Swiggy",
    "TATATECH": "Tata Technologies",
}
EXCHANGES = {"NS": "NSE", "BO": "BSE"}
YAHOO_CODES = {"NS": "NSI", "BO": "BSE"}
SYMBOL = re.compile(r"[A-Z0-9][A-Z0-9&_-]{0,29}\.(?:NS|BO)")
# Shortcuts only. A provider response must independently match the selected listing.
STARTERS = {f"{ticker}.{suffix}": name for suffix in EXCHANGES for ticker, name in SEED.items()}


def exchange(symbol: str) -> str:
    return EXCHANGES[symbol.rsplit(".", 1)[1]]


def search_label(symbol: str, names: dict[str, str]) -> str:
    if symbol not in names:
        return symbol
    return f"{names[symbol]}  ·  {symbol}  ·  {exchange(symbol)}"


def clean_query(text: str) -> str:
    query = " ".join(text.split())
    if not re.fullmatch(r"[\w&][\w &'.()\-]{0,79}", query) or not any(c.isalnum() for c in query):
        return ""
    if " " not in query and "." in query and not SYMBOL.fullmatch(query.upper()):
        return ""
    return query


def listings(quotes: list[dict], query: str = "") -> dict[str, str]:
    """Keep distinct exchange listings. Never change the suffix on a search hit."""
    output = {}
    exact = query.upper() if SYMBOL.fullmatch(query.upper()) else None
    for item in quotes:
        if not isinstance(item, dict):
            continue
        symbol = str(item.get("symbol", "")).upper()
        if not SYMBOL.fullmatch(symbol) or (exact and symbol != exact):
            continue
        if item.get("exchange") != YAHOO_CODES[symbol[-2:]] or item.get("quoteType") != "EQUITY":
            continue
        name = item.get("longName") or item.get("longname") or item.get("shortName") or item.get("shortname")
        if isinstance(name, str) and name.strip():
            output[symbol] = name.strip()
    return output
