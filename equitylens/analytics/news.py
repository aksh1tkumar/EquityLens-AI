"""Transparent, local headline analysis. No text generation or price attribution."""

import re
from urllib.parse import urlsplit

# In order of priority. A headline may trigger several review questions.
EVENTS = [
    ("Regulation & legal", r"fine[ds]?|penalt(?:y|ies)|probe|lawsuit|fraud|regulat\w*|sebi|litigation|sanctions?",
     "Risk and cash flow · Check whether a liability has been recognised and whether an appeal is pending."),
    ("Input costs", r"(?:input|raw material|commodity) costs? (?:ris\w*|increas\w*|surge\w*|up)",
     "Profitability · Check whether selling prices can offset higher input costs."),
    ("Dilution", r"dilution|dilutive|rights issue|share issuance|issues? shares|preferential allotment",
     "Shareholder value · Compare the new share count and expected return on proceeds with the prior per-share base."),
    ("Borrowing", r"borrows?|debt (?:rises?|increases?|up|surges?)|new debt|raises? debt",
     "Cash flow · Check refinancing dates and the new interest burden against operating cash."),
    ("Earnings", r"profits?|earnings|results?|ebitda|loss(?:es)?|q[1-4]|margins?",
     "Profitability and valuation · Separate recurring changes from exceptional items before revising earnings."),
    ("Revenue", r"sales|revenue|turnover",
     "Revenue · Test whether changes come from volume, pricing or currency and whether they convert to cash."),
    ("Acquisitions", r"takeover|merger|acqui\w*|buys? stake",
     "Valuation · Compare consideration and financing costs with incremental cash flows and integration risks."),
    ("Management", r"ceo|cfo|chairman|resign\w*|appoint\w*|director",
     "Business risk · Review succession, continuity and changes in capital allocation."),
    ("Expansion", r"expan\w*|launch\w*|new plant|capacity|opens?",
     "Revenue and cash flow · Capacity can support sales but upfront spending may reduce free cash flow."),
    ("Contracts", r"contracts?|orders?|deal|partner\w*",
     "Revenue · Verify the enforceable contract value, duration and delivery costs."),
    ("Fundraising", r"fundrais\w*|raises?|bonds?|qip|financing",
     "Cash flow · Check issue terms, debt service and intended use of proceeds."),
    ("Dividend", r"dividends?", "Cash flow · Compare the distribution with sustainable cash generation."),
    ("Buyback", r"buybacks?|buy-backs?|repurchase\w*", "Shareholder value · Check the repurchase price and resulting share count."),
    ("Split / bonus", r"stock split|bonus (?:issue|shares)|share split", "Shareholder value · Recheck per-share comparability."),
    ("Company announcement", r"agm|meeting|announc\w*|disclos\w*|filing",
     "Business risk · Check the original filing for binding terms."),
    ("Industry", r"industry|sector|tariffs?|peers?", "Business risk · Check the company's exposure before extrapolating."),
]
GOOD = r"growth|grew|rises?|rose|beats?|wins?|profit jumps?|profits? up|surges?|gains?|improves?|record profit|expansion|upgrades?"
BAD = r"declines?|down|falls?|fell|loss(?:es)?|misses|cuts?|drops?|slumps?|fines?|fined|penalt(?:y|ies)|fraud|plunges?|downgrades?"
HEDGE = r"may|might|could|reportedly|rumou?rs?|unlikely|denies|no|not|expects?|plans?|considers?|forecasts?|lower costs?|loss narrows|debt rises|costs? rise"


def hits(pattern, title):
    return re.findall(r"\b(?:" + pattern + r")\b", title.lower())


def interpret(title):
    positive, negative, hedge = [hits(p, title) for p in (GOOD, BAD, HEDGE)]
    events = [(c, note) for c, regex, note in EVENTS if hits(regex, title)]
    if hedge or "?" in title or (positive and negative):
        tone, why = "Uncertain", "Conditional, questioning, negated or conflicting wording"
    elif positive or negative:
        tone = "Positive" if positive else "Negative"
        why = f"{tone} terms in the headline"
    else:
        tone, why = "Neutral", "No directional rule matched"
    return dict(category=events[0][0] if events else "Other", tone=tone, reason=why,
                keywords=", ".join(dict.fromkeys(positive + negative + hedge)),
                implications=[note for _, note in events])


def clean(value):
    return " ".join(re.findall(r"[a-z0-9]+", str(value).lower()))


def relevant(symbol, name, title):
    company = re.sub(r"\s+(limited|ltd)$", "", clean(name))
    code = symbol.split(".")[0]
    aliases = [company]
    if len(code) >= 5 or code in ("TCS", "ITC", "SBI"):
        aliases.append(code.lower())
    aliases += {"SBIN": ["state bank of india", "sbi"], "HINDUNILVR": ["hul"],
                "INFY": ["infosys"], "HDFCBANK": ["hdfc bank"]}.get(code, [])
    return any(len(a) >= 3 and f" {a} " in f" {clean(title)} " for a in aliases)


def valid_link(link):
    try:
        url = urlsplit(link)
        return (url.scheme == "https" and bool(url.hostname) and not url.username
                and not re.search(r"[\s\\<>]", link))
    except (ValueError, TypeError):
        return False


def select(items, symbol, name, now):
    seen, news = set(), []
    for item in sorted(items, key=lambda r: r["time"], reverse=True):
        title, link = item["title"], item["link"]
        if not title or not valid_link(link) or not item["publisher"] or item["time"] > now:
            continue
        if not item.get("issuer") and not relevant(symbol, name, title):
            continue
        keys = {clean(title), link.split("?")[0].split("#")[0]}
        if keys & seen:
            continue
        seen.update(keys)
        news.append(dict(item, symbol=symbol, **interpret(title)))
    return news
