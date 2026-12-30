"""Consistent retrospective peer measures from the annual financial engine."""

from statistics import mean, median

from equitylens.analytics.growth import growth
from equitylens.analytics.ratios import ratios
from equitylens.data.market import number

MULTIPLES = ("P/E", "P/B", "EV / EBITDA", "EV / revenue", "P/S")
RATIOS = ("EBITDA margin", "Operating margin", "Net profit margin", "ROE", "ROA", "ROCE",
          "Debt / equity", "Interest coverage", "Current ratio", "Net debt / EBITDA",
          "CFO / net income", "Dividend yield", "Gross NPA ratio", "Net NPA ratio", "Capital adequacy")
LOWER = {"Debt / equity", "Net debt / EBITDA", "Gross NPA ratio", "Net NPA ratio"}


def metrics(book, day):
    r = book.rows[day]
    result = {k: number(v.value) for k, v in ratios(book, day).items() if k in RATIOS + MULTIPLES}
    for k in MULTIPLES:
        result[k] = number(result.get(k), positive=True)
    if r.get("profit", 0) <= 0:
        result["P/E"] = None
    if r.get("equity", 0) <= 0:
        result["P/B"] = result["Debt / equity"] = None
    for key in ("gnpa", "nnpa", "car"):
        if key in r:
            result[{"gnpa": "Gross NPA ratio", "nnpa": "Net NPA ratio", "car": "Capital adequacy"}[key]] = r[key]
    rates = growth(book, day)
    result.update({"Revenue growth": number(rates["YoY"]["revenue"]),
                   "Profit growth": number(rates["YoY"]["profit"]),
                   "3Y revenue CAGR": number(rates["3Y CAGR"]["revenue"])})
    cap = r["price"] * r["shares"] if r.get("shares", 0) > 0 and r.get("price", 0) > 0 else None
    for key, val in [("Market cap", cap), ("Revenue", r.get("revenue")), ("Net profit", r.get("profit")),
                     ("FCF", r.get("fcf")), ("CFO", r.get("cfo")), ("NII", r.get("nii"))]:
        if book.industrial or key not in ("FCF", "CFO"):
            result[key] = val/book.scale if val is not None else None
    return result


def comparable(target, peer, day, industry, peer_industry):
    if peer.source.symbol.split(".")[0] == target.source.symbol.split(".")[0]:
        return "Duplicate issuer"
    if not industry or industry != peer_industry or target.sector != peer.sector:
        return "Unrelated or unknown industry"
    if day not in peer.rows or not peer.annual or target.source.currency != peer.source.currency:
        return "Reporting date or currency differs"
    if peer.basis != target.basis:
        return "Accounting scope differs"
    if not target.origins.get((day, "price")) or target.origins.get((day, "price")) != peer.origins.get((day, "price")):
        return "No matching fiscal close date"
    return ""


def implied(key, multiple, row):
    shares = number(row.get("shares"), positive=True)
    if not shares or not number(multiple, positive=True):
        return None
    base = row.get({"P/E": "eps", "P/B": "common", "P/S": "revenue",
                    "EV / EBITDA": "ebitda", "EV / revenue": "revenue"}[key])
    if not number(base, positive=True):
        return None
    if key == "P/E":
        return multiple * base if row.get("profit", 0) > 0 else None
    equity = base * multiple
    if key.startswith("EV"):
        if not {"debt", "cash"} <= row.keys():
            return None
        equity += row["cash"] - row["debt"]
    return equity/shares if equity > 0 else None


def comparison(row, target, peers):
    result = []
    for key in MULTIPLES:
        values = [m[key] for m in peers if number(m.get(key), positive=True)]
        mid = median(values) if values else None
        own = target.get(key)
        price = implied(key, mid, row) if own else None
        result.append({"Multiple": key, "Company": own, "Peers": len(values), "Median": mid,
                       "Mean": mean(values) if values else None, "Implied ₹": price,
                       "Premium %": (own/mid - 1)*100 if own and mid else None})
    return result
