"""Local issuer research. Never forward another issuer's evidence to AI."""
import re

from equitylens.analytics.peers import metrics
from equitylens.data.directory import CATALOG, INDEX, SEED, SYMBOL, normalized, preferred
from equitylens.data.market import matches, number


def listings(question, active):
    """Take longest exact issuer phrases. Never turn a fuzzy guess into evidence."""
    words = re.findall(r"[\w&-]+(?:\.(?:NS|BO)\b)?", question, re.I)
    found = []
    i = 0
    while i < len(words):
        raw = words[i].upper()
        if SYMBOL.fullmatch(raw):
            code = raw[:-3]
            symbol = preferred(INDEX.get(code, ())) if code.isdecimal() and raw.endswith(".BO") else raw
            found.append(symbol or raw)
            i += 1
            continue
        for end in range(min(i + 10, len(words)), i, -1):
            phrase = " ".join(words[i:end])
            key = normalized(phrase)
            symbol = preferred(INDEX.get(key, ()), active)
            if not symbol:
                continue
            # Common words can be tickers too (e.g. CURRENT in "current ratio").
            if key in {"current", "beta", "total", "global", "safe", "bse", "idea"}:
                continue
            row = CATALOG[symbol]
            if (end == i + 1 and row.ticker not in SEED and key != normalized(row.name)
                    and not phrase.isupper() and not phrase.isdecimal()
                    and not normalized(row.name).startswith(key + " ")):
                continue
            found.append(symbol)
            i = end
            break
        else:
            i += 1
    return list(dict.fromkeys(found))


def compare(symbols, load):
    records = []
    for symbol in symbols:
        data, book = load(symbol)
        if (data.symbol != symbol or book.source.symbol != symbol or not matches(symbol,data.info)
                or not book.annual or not book.dates):
            return f"Annual evidence unavailable for {symbol}. No comparison issued.", [], []
        records.append((data,book))
    books = [book for _, book in records]
    common = set.intersection(*(set(book.dates) for book in books))
    if not common:
        return "No common fiscal year end. Comparison withheld.", [], []
    day=max(common)
    table=[]
    refs=[]
    observations=[f"Annual comparison · {day.date()}"]
    values=[]
    for data,book in records:
        refs.append(f"{data.symbol} · Yahoo Finance · {book.basis} · {book.unit} · retrieved {book.source.fetched:%Y-%m-%d %H:%M IST}")
        row=book.rows[day]
        m=metrics(book,day)
        for key,title in [("debt","Debt"),("cash","Cash")]:
            m[title]=row[key]/book.scale if key in row else None
        values.append(m)
    if len({book.source.currency for book in books}) > 1:
        observations.append("Different reporting currencies. Compare percentages and multiples only. No FX conversion.")
    if len({book.basis for book in books}) > 1 or any("unspecified" in x.basis.lower() for x in books):
        observations.append("Check reporting scope before drawing conclusions.")
    fields = ("Revenue","Revenue growth","Net profit","Operating margin","Net profit margin","ROE","ROCE",
              "Debt","Cash","CFO","FCF","Current ratio","Interest coverage","Debt / equity","P/E","P/B","EV / EBITDA")
    for key in fields:
        line={"Annual measure":key}
        for (data,book),m in zip(records,values):
            unit=book.unit if key in ("Revenue","Net profit","Debt","Cash","CFO","FCF") else (
                "%" if key.endswith(("margin","growth")) or key in ("ROE","ROCE") else "×")
            v=number(m.get(key))
            line[data.symbol]=f"{v:,.2f} {unit}" if v is not None else "Unavailable"
        table.append(line)
    for key in ("Revenue growth","Net profit margin","ROE"):
        x = number(values[0].get(key))
        for symbol, metrics_row in zip(symbols[1:], values[1:]):
            y = number(metrics_row.get(key))
            if x is not None and y is not None:
                observations.append(f"{key} · {symbols[0]} minus {symbol} = {x-y:+.2f} percentage points.")
    for symbol,m in zip(symbols,values):
        for key,limit in (("Current ratio",1.5),("Interest coverage",3),("CFO / net income",1)):
            v=number(m.get(key))
            if v is not None and v<limit:
                observations.append(f"{symbol} · Review {key} at {v:.2f}× against the {limit:g}× screen.")
    observations.append("Check cash conversion and debt service before interpreting return differences. Fiscal multiples require compatible INR prices. This comparison does not enter the peer valuation.")
    return "\n".join(observations),table,refs
