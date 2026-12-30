"""Company header, sourced market information."""

from base64 import b64encode
from html import escape
from urllib.parse import urlsplit

from equitylens.data.directory import exchange
from equitylens.data.market import instant
from equitylens.ui.formatting import compact, metrics, money

MODULES = {
    "Overview": ("home", ""),
    "Fundamentals": ("account_balance", "Income, balance sheet and cash flow statements, financial ratios and growth."),
    "Technical Analysis": ("candlestick_chart", "Price history, moving averages, RSI and MACD."),
    "Ownership": ("group", "Shareholding patterns and changes in institutional ownership."),
    "News & Events": ("newspaper", "Company news with publication dates, sources and sentiment analysis."),
    "Valuation": ("calculate", "Discounted cash flow analysis with editable assumptions and sensitivity tables."),
    "Peer Comparison": ("account_tree", "Compare industry peers on operating metrics and valuation multiples."),
    "Financial Health": ("monitor_heart", "Experimental financial health score and supporting evidence."),
    "Risk Analysis": ("shield", "Financial, market, ownership and regulatory risk screens."),
    "Research Summary": ("summarize", "A rule-based overview of the selected company."),
    "AI Research Assistant": ("auto_awesome", "Ask questions about company filings, risks and financial calculations."),
    "Research Reports": ("description", "Download company research as a PDF or Excel workbook."),
    "Methodology": ("menu_book", "Calculations, limitations and sources."),
    "Settings": ("settings", "Display and privacy preferences."),
}

def icon(svg: str) -> str:
    """Serve trusted local icon artwork as images. Streamlit strips inline SVG."""
    encoded = b64encode(svg.encode("utf-8")).decode("ascii")
    return f'<img alt="" src="data:image/svg+xml;base64,{encoded}">'


CANDLES = icon("""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 36 36" fill="none" stroke="#39e7ac" stroke-width="2">
<path d="M8 9v19m10-24v22m10-16v22"/>
<path fill="#0c2430" d="M5 13h6v10H5zM15 9h6v10h-6zM25 16h6v10h-6z"/>
</svg>""")


def card(title: str, content: str, style: str = "") -> str:
    return f'<section class="panel {style}"><h3>{escape(title)}</h3>{content}</section>'


def panel(title, values):
    rows = "".join(f"<div><dt>{escape(label)}</dt><dd>{escape(value)}</dd></div>"
                   for label, value in values.items())
    return card(title, f"<dl>{rows}</dl>", "populated")


def identity(symbol, name, data):
    q = data.quote() if data else {}
    info = data.info if data else {}
    classification = " · ".join(escape(str(info[k])) for k in ("sector", "industry") if info.get(k))
    price = money(q.get("price"))
    delta = ""
    stamp = "Price unavailable"
    if q:
        fmt = "%d %b %Y, %H:%M IST" if q["timed"] else "%d %b %Y · Daily bar"
        stamp = q["time"].strftime(fmt)
        if "change" in q:
            tone = "up" if q["change"] > 0 else "down" if q["change"] < 0 else ""
            delta = f'<b class="{tone}">{q["change"]:+.2f} ({q["percent"]:+.2f}%)</b>'
    return f"""
    <div class="identity">
      <span class="monogram" aria-hidden="true">{escape(symbol[:2])}</span>
      <div class="name"><h1>{escape(name)}</h1>
        <small>{escape(symbol)} <span>·</span> {exchange(symbol)} <span>·</span> INR{(" · " + classification) if classification else ""}</small>
      </div>
      <div class="quote"><strong>{price}</strong> {delta}<small>{stamp}</small></div>
    </div>"""


def market_panel(info, annual=None):
    quarter = instant(info.get("mostRecentQuarter"))
    date = quarter.strftime("%d %b %Y") if quarter else "date unavailable"
    return panel("Key metrics", metrics(info) | (annual or {})) + f"""
        <small class="footnote">TTM = trailing 12 months<br>MRQ = most recent quarter · {date}</small>"""


def trading(data):
    q = data.quote() if data else {}
    info = data.info if data else {}
    fields = {
        "Previous close": money(q.get("previous")),
        "Open": money(q.get("Open")),
        "Day high": money(q.get("High")),
        "Day low": money(q.get("Low")),
        "Volume (shares)": compact(q.get("Volume")),
        "3M avg. volume": compact(info.get("averageDailyVolume3Month")),
    }
    return '<div class="strip panel">' + "".join(
        f'<div><small>{label}</small><strong>{value}</strong></div>' for label, value in fields.items()
    ) + "</div>"


def profile(info):
    url = info.get("website") or ""
    link = ""
    try:
        parsed = urlsplit(url)
        if parsed.scheme in ("https", "http") and parsed.hostname and not parsed.username:
            link = f'<a href="{escape(url)}" target="_blank" rel="noopener noreferrer">{escape(parsed.hostname)} ↗</a>'
    except ValueError:
        pass
    fields = [info.get(key) for key in ("sector", "industry", "city", "country")]
    tags = " · ".join(escape(str(value)) for value in fields if value)
    summary = escape(str(info.get("longBusinessSummary") or "Business description unavailable."))
    return f"""
      <section class="panel profile">
        <div class="label-line"><h3>Company overview</h3>{link}</div>
        <small>{tags or "Sector and industry unavailable"}</small>
        <details><summary>Business description</summary><p>{summary}</p></details>
      </section>"""


def preview_chart():
    return f"""<section class="panel chart"><h3>Price history</h3>
      <div class="plot">{CANDLES}<strong>Demo mode</strong>
      <small>Market data is disconnected.</small></div>
    </section>"""
