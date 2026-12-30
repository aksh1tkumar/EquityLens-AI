"""Explicit local smoke check only. Never collected by pytest. Print coverage, no secrets."""

from time import sleep
import logging

logging.disable(logging.WARNING)
from equitylens.data import provider, statements, news, peers
from equitylens.data.disclosures import issuer_history
from equitylens.analytics import valuation, technical, summary
from equitylens.analytics.statements import normalize
from equitylens.analytics.peers import metrics, comparable, comparison

SYMBOLS = """RELIANCE.NS TCS.NS INFY.NS ITC.NS HINDUNILVR.NS TATATECH.NS SWIGGY.NS HDFCBANK.NS
SBIN.NS BAJFINANCE.NS RELIANCE.BO WIPRO.NS""".split()


def inspect(symbol, index):
    data = provider.snapshot(symbol)
    assert data.symbol == symbol
    name = data.info.get("longName", symbol)
    book = normalize(statements.fetch(data, "yearly"), data.info, data.daily)
    prices = technical.indicators(data.daily)
    beta = technical.compare(prices, index)
    filing = issuer_history(symbol, name)
    articles = news.feed(symbol, name)
    events = news.events(data, news.calendar(symbol)[0])
    record = summary.build(data, book, prices, filing, "Issuer", articles)
    model = "blocked"
    if not valuation.eligibility(book):
        row = book.rows[book.dates[-1]]
        # Deliberately hypothetical stress inputs for the smoke test only.
        guesses = valuation.suggestions(valuation.history(book))
        if valuation.operating_capital(row) is not None and "minority" in row and None not in guesses.values():
            try:
                valuation.dcf(**guesses, revenue=row["revenue"], opening_wc=valuation.operating_capital(row),
                              debt=row["debt"], shares=row["shares"], cash=0, assets=0,
                              claims=row["minority"], terminal=4, wacc=11)
                model = "run"
            except ValueError:
                model = "rejected"
        else:
            model = "manual"
    candidates, issue = peers.suggestions(symbol, data.info.get("industry"))
    print(symbol, book.sector, book.source.currency, len(prices), len(book.dates),
          len(beta.dropna()), len(filing), len(articles[0]), len(events), len(candidates), model,
          record["health"]["total"], len(record["risks"]), data.warnings, articles[2], flush=True)
    return book, data.info.get("industry")


if __name__ == "__main__":
    index, error = provider.benchmark()
    print("Index", len(index), error)
    books = {}
    for ticker in SYMBOLS:
        books[ticker] = inspect(ticker, index)
        sleep(1)
    t, one = books["TCS.NS"]
    w, two = books["WIPRO.NS"]
    if t.dates and w.dates:
        day = t.dates[-1]
        reason = comparable(t, w, day, one, two)
        print("Peer check", reason or len(comparison(t.rows[day], metrics(t, day), [metrics(w, day)])))
