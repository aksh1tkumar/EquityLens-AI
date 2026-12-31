"""Indian equity identifiers, offline suggestions and provider search filtering."""

import csv
import re
import unicodedata
from collections import defaultdict
from dataclasses import dataclass
from difflib import get_close_matches
from pathlib import Path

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
ALIASES = {
    "RELIANCE": ("RIL",), "SBIN": ("SBI",), "LT": ("L&T",),
    "HINDUNILVR": ("HUL",), "LICI": ("LIC",), "HDFCBANK": ("HDFC Bank",),
    "IRFC": ("Indian Railway Finance Corporation",), "VMM": ("Vishal Mega Mart",),
    "DIXON": ("Dixon Technologies",),
}


@dataclass(frozen=True)
class Listing:
    symbol: str
    name: str
    sector: str = ""
    bse_code: str = ""
    isin: str = ""

    @property
    def ticker(self):
        return self.symbol.rsplit(".", 1)[0]


def normalized(text):
    text = unicodedata.normalize("NFKD", text.casefold()).encode("ascii", "ignore").decode()
    text = re.sub(r"[^a-z0-9]+", " ", text.replace("&", " and ")).strip()
    return re.sub(r"\s+(limited|ltd)$", "", text)


def load_directory(path):
    with path.open(encoding="utf8", newline="") as stream:
        provenance = next(stream).strip("# \n")
        rows = [Listing(**row) for row in csv.DictReader(stream)]
    # Familiar issuers first in the unfiltered menu. Never invent a second listing.
    rows.sort(key=lambda x: (x.ticker not in SEED, x.symbol.endswith(".BO"), len(x.ticker), x.name))
    return {x.symbol: x for x in rows}, provenance


CATALOG, PROVENANCE = load_directory(Path(__file__).with_name("listings.csv"))
STARTERS = {s: row.name for s, row in CATALOG.items()}


def exchange(symbol: str) -> str:
    return EXCHANGES[symbol.rsplit(".", 1)[1]]


def search_label(symbol: str, names: dict[str, str]) -> str:
    if symbol not in names:
        return symbol
    row = CATALOG.get(symbol)
    extra = []
    if row:
        if row.bse_code:
            extra.append(row.bse_code)
        extra.extend(a for a in ALIASES.get(row.ticker, ()) if a.lower() not in row.name.lower())
    return " | ".join([names[symbol], symbol, exchange(symbol), *extra])


def build_index():
    index = defaultdict(list)
    for symbol, row in CATALOG.items():
        for term in (row.ticker, row.name, row.bse_code, row.isin, *ALIASES.get(row.ticker, ())):
            if term:
                key = normalized(term)
                if key and symbol not in index[key]:
                    index[key].append(symbol)
    return dict(index)


INDEX = build_index()


def preferred(symbols, active=None):
    """Only default to NSE when the exchange variants refer to the same issuer."""
    if len(symbols) == 1:
        return symbols[0]
    if symbols and len({normalized(CATALOG[s].name) for s in symbols}) == 1:
        if active in symbols:
            return active
        return next((s for s in symbols if s.endswith(".NS")), None)
    return None


def lookup(query):
    """Return exact and suggested listings separately. Never auto-select a fuzzy match."""
    raw = query.strip().upper()
    if SYMBOL.fullmatch(raw):
        if raw in CATALOG:
            return [raw], []
        if raw.endswith(".BO") and raw[:-3].isdigit():
            return [s for s in INDEX.get(raw[:-3], ()) if s.endswith(".BO")], []
        return [], []
    key = normalized(query)
    if not key or len(key) > 80:
        return [], []
    exact = INDEX.get(key, [])
    if exact:
        return exact, []
    if key.isdecimal():
        return [], []
    hits = [k for k in INDEX if key in k]
    hits.sort(key=lambda k: (not k.startswith(key), len(k)))
    if not hits and len(key) >= 4:
        hits = get_close_matches(key, INDEX, n=5, cutoff=.8)
    return [], list(dict.fromkeys(s for k in hits for s in INDEX[k]))[:12]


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
