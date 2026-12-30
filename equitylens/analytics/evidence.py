"""A listing-specific, local evidence package shared by chat and exports."""

from hashlib import sha256
import json

import pandas as pd

from equitylens.analytics import growth, peers, summary, technical, valuation
from equitylens.analytics.ratios import ratios
from equitylens.analytics.review import review
from equitylens.data.market import matches, number, price_return, ranges


def fingerprint(values):
    return sha256(json.dumps(values, sort_keys=True, default=str, ensure_ascii=False).encode()).hexdigest()


def assemble(data, book, prices, holdings, origin, feed, events=(), peers_by_symbol=None,
             inputs=None, benchmark=None, notices=()):
    """Caller supplies matched, session-local peers and the last successful DCF."""
    if not book.annual or data.symbol != book.source.symbol or (
            data.info.get("symbol") and not matches(data.symbol, data.info)):
        raise ValueError("Unverified listing or period.")
    peers_by_symbol = peers_by_symbol or {}
    matched = list(peers_by_symbol.values())
    day = book.dates[-1] if book.dates else None
    row = book.rows.get(day, {})
    reasons = list(data.warnings) + list(book.issues) + list(notices)
    model = {}
    blocked = valuation.eligibility(book)
    if inputs and not blocked:
        if any(inputs[k] != row[k] for k in ("revenue", "shares", "debt")):
            raise ValueError("Model base has changed.")
        model = dict(inputs=dict(inputs), result=valuation.dcf(**inputs), grid=valuation.sensitivity(inputs))
    record = summary.build(data, book, prices, holdings, origin, feed, matched)
    ratios_by_date = {d: ratios(book, d) for d in book.dates}
    flags, notes = review(book, ratios_by_date, day) if day is not None else ([], {})
    latest = prices.iloc[-1] if len(prices) else None
    paired = technical.compare(prices, benchmark) if benchmark is not None else pd.DataFrame()
    relative = peers.comparison(row, record["annual"], matched) if matched else []
    record.update(
        data=data, book=book, quote=data.quote(), market_cap=number(data.info.get("marketCap"), positive=True),
        returns={k: price_return(v) for k, v in ranges(data).items()},
        activity=technical.market_observations(latest) if latest is not None else {},
        indicators=latest.to_dict() if latest is not None else {}, benchmark=paired,
        holdings=holdings, events=list(events), articles=feed[0], ratios=ratios_by_date,
        growth={d: growth.growth(book, d) for d in book.dates}, flags=flags, notes=notes,
        peers=peers_by_symbol, relative=relative, model=model,
        restriction=blocked or "No current model. Complete the assumptions in Valuation.",
        notices=[x for x in reasons + [feed[2]] if x],
    )
    record["id"] = fingerprint([
        data.symbol, data.fetched, record["quote"], data.info, book.source.fetched, book.basis,
        [str(d) for d in book.dates], list(book.rows.values()), record["market"], record["returns"],
        origin, holdings.to_json(date_format="iso"), feed, list(events), peers_by_symbol, inputs,
    ])
    return record


def sources(record):
    book, data = record["book"], record["data"]
    stamp = record["quote"].get("time")
    quote = (stamp.strftime("%d %b %Y %H:%M IST" if record["quote"].get("timed") else "%d %b %Y close")
             if stamp else "unavailable")
    fy = str(record["fiscal_date"].date()) if book.dates else "unavailable"
    lines = [
        f"{data.symbol} · Yahoo Finance via yfinance · quote {quote} · retrieved {data.fetched:%d %b %Y %H:%M IST}",
        f"Annual through {fy} · {book.unit if book.dates else 'unit unavailable'} · {book.basis} · "
        f"retrieved {book.source.fetched:%d %b %Y %H:%M IST}",
        f"News checked {record['news_checked']:%d %b %Y %H:%M IST} · coverage incomplete",
    ]
    if record["ownership"]:
        lines.append(f"{record['ownership']['source']} · {record['ownership']['date'].date()}")
    return lines
