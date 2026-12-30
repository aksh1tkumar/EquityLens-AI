"""Collect the active session's evidence, without caching private records."""

from streamlit import session_state as state

from equitylens.analytics.evidence import assemble
from equitylens.data import news, provider
from equitylens.ui import ownership, technicals
from equitylens.ui.valuation import annual


def current(book, label):
    item = state.get(label + "_" + book.source.symbol)
    if item and book.dates and item[:2] == (book.dates[-1], book.source.fetched):
        return item[2]


def report_peers(data, book, candidates, load, limit=6):
    """Bound discovery, then recheck each exact annual observation independently."""
    from equitylens.analytics.peers import comparable, metrics
    from equitylens.data.directory import SYMBOL
    from equitylens.data.market import matches
    if not book.dates or not book.source.currency or not data.info.get("industry"):
        return {}
    day = book.dates[-1]
    seen = {data.symbol.split(".")[0]}
    results = {}
    for code in candidates[:12]:
        if not SYMBOL.fullmatch(code) or code[-2:] != data.symbol[-2:] or code.split(".")[0] in seen:
            continue
        seen.add(code.split(".")[0])
        other = load(code)
        if provider.LIMIT in other.warnings:
            break
        if other.symbol != code or not matches(code, other.info):
            continue
        if other.info.get("financialCurrency") != book.source.currency:
            continue
        annual_book = annual(other)
        if provider.LIMIT in str(annual_book.issues):
            break
        if annual_book.source.symbol != code or comparable(
                book, annual_book, day, data.info.get("industry"), other.info.get("industry")):
            continue
        results[code] = metrics(annual_book, day) | {"Issuer": other.info.get("longName") or code}
        if len(results) >= limit:
            break
    return results


def collect(data, name, *, with_index=False, discover=False):
    book = annual(data)
    symbol = data.symbol
    prices = technicals.computed(symbol, data.daily)
    holdings, origin = ownership.active(symbol, name)
    feed = news.feed(symbol, name)
    calendar, issue = news.calendar(symbol)
    index, warning = provider.benchmark() if with_index else (None, "")
    matched = current(book, "peer_table")
    if (discover and matched is None and "peers_" + symbol not in state
            and book.dates and book.source.currency == "INR" and (book.dates[-1], "price") in book.origins):
        from equitylens.data.peers import suggestions
        candidates, problem = suggestions(symbol, data.info.get("industry"))
        if not problem:
            matched = report_peers(data, book, candidates, provider.snapshot)
            state["peer_table_" + symbol] = (book.dates[-1], book.source.fetched, matched)
    return assemble(data, book, prices, holdings, origin, feed, news.events(data, calendar),
                    matched, current(book, "model_inputs"), index, (issue, warning))
