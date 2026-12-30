"""Local two-company research. Never forward another issuer's evidence to AI."""
import re

from equitylens.analytics.peers import metrics
from equitylens.data.directory import SEED
from equitylens.data.market import matches, number


def listings(question, active):
    found = []
    for ticker, name in SEED.items():
        for alias in {ticker, name}:
            if alias != "LT" or "LT" in question.upper():
                match = re.search(r"(?<![\w&])" + re.escape(alias) + r"(?:\.(NS|BO))?(?![\w&])", question, re.I)
                if match:
                    suffix = match[1] or (active[-2:] if active.startswith(ticker+".") else "NS")
                    found.append((match.start(), ticker+"."+suffix.upper()))
    found.extend((m.start(),m.group().upper()) for m in re.finditer(r"\b[A-Z0-9&_-]+\.(?:NS|BO)\b",question,re.I) if len(m.group())<=33)
    return list(dict.fromkeys(sym for _,sym in sorted(found)))


def compare(symbols, load):
    records = []
    for symbol in symbols:
        data, book = load(symbol)
        if (data.symbol != symbol or book.source.symbol != symbol or not matches(symbol,data.info)
                or not book.annual or not book.dates):
            return f"Annual evidence unavailable for {symbol}. No comparison issued.", [], []
        records.append((data,book))
    (_,a),(_,b)=records
    common=set(a.dates).intersection(b.dates)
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
    if a.source.currency != b.source.currency:
        observations.append("Different reporting currencies. Compare percentages and multiples only. No FX conversion.")
    if a.basis != b.basis or any("unspecified" in x.basis.lower() for x in (a,b)):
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
        x,y=[number(v.get(key)) for v in values]
        if x is not None and y is not None:
            observations.append(f"{key} · {symbols[0]} minus {symbols[1]} = {x-y:+.2f} percentage points.")
    for symbol,m in zip(symbols,values):
        for key,limit in (("Current ratio",1.5),("Interest coverage",3),("CFO / net income",1)):
            v=number(m.get(key))
            if v is not None and v<limit:
                observations.append(f"{symbol} · Review {key} at {v:.2f}× against the {limit:g}× screen.")
    observations.append("Check cash conversion and debt service before interpreting return differences. Fiscal multiples require compatible INR prices. This comparison does not enter the peer valuation.")
    return "\n".join(observations),table,refs
