"""Fundamentals pages. Each render builds a consistent view of a single filing set."""

from html import escape

import streamlit as st

from equitylens.analytics.growth import growth
from equitylens.analytics.ratios import ratios
from equitylens.analytics.review import review
from equitylens.analytics.statements import COUNTS, LABELS, PER_SHARE, PERCENT, SCHEMA, SPECIAL, normalize, previous
from equitylens.analytics.validation import validate
from equitylens.data import statements
from equitylens.ui import dashboard
from equitylens.ui.financial_charts import CHARTS, FINANCIAL, figure
from equitylens.ui.formatting import indian

TABS = ["Financial Overview", "Income Statement", "Balance Sheet", "Cash Flow Statement",
        "Financial Ratios", "Growth Analysis", "Financial Red Flags", "Financial Insights"]


def fmt(value, book, unit="", signed=False):
    if value is None:
        return "N/A"
    if isinstance(value, str):
        return value
    if unit == book.unit:
        value /= book.scale
    elif unit == "million shares":
        value /= 1e6
    prefix = "+" if signed and value > 0 else ""
    suffix = unit if unit in ("%", "×") else ""
    return prefix + indian(value) + suffix


def fact_unit(key, book):
    if key in PER_SHARE:
        return book.source.currency
    if key in COUNTS:
        return "million shares"
    if key in PERCENT:
        return "%"
    return book.unit


def table(title, columns, rows):
    """Scrollable read-only table with a sticky metric name and accessible formula hints."""
    headers = "".join(f"<th>{escape(str(x))}</th>" for x in columns)
    body = []
    for name, hint, values in rows:
        hint_attr = f' title="{escape(hint)}"' if hint else ""
        cells = "".join(f'<td class="{"missing" if value in ("N/A", "Not meaningful") else ""}">{escape(value)}</td>'
                        for value in values)
        cls = "subtotal" if name.startswith(("Total ", "Net profit", "EBITDA", "Operating profit",
                                             "Calculated free", "Closing cash")) else ""
        body.append(f'<tr class="{cls}"><th scope="row"{hint_attr}>{escape(name)}{" ⓘ" if hint else ""}</th>{cells}</tr>')
    st.html(f"""<div class="fin-table" tabindex="0"><table>
        <thead><tr><th>{escape(title)}</th>{headers}</tr></thead>
        <tbody>{"".join(body)}</tbody></table></div>""")


def header_dates(dates):
    return [d.strftime("%d %b %Y") for d in dates]


def statement_table(book, dates, keys, title):
    rows = []
    for key in keys:
        unit = fact_unit(key, book)
        title_key = LABELS[key] + (f" ({unit})" if unit != book.unit else "")
        origins = sorted({book.origins[d, key] for d in dates if (d, key) in book.origins})
        hints = " | ".join(origins) or "Source field unavailable"
        rows.append((title_key, hints, [fmt(book.rows[d].get(key), book, unit) for d in dates]))
    table(title, header_dates(dates), rows)


def statement(book, dates, kind):
    keys = [k for k in SCHEMA[kind] if k not in SPECIAL or not book.industrial]
    if kind == "Cash" and book.industrial:
        keys.insert(keys.index("reported_fcf") + 1, "fcf")
    if kind == "Balance":
        keys.append("price")
    if kind not in book.source.frames:
        st.info("Yahoo Finance supplied no statement for this frequency. Missing cash flows are never inferred from annual totals.")
        return
    with st.expander(f"{kind} · standardised figures", expanded=True):
        statement_table(book, dates, keys, book.unit)
    with st.expander("Source fields and calculations"):
        rows = [(LABELS[k], "", [book.origins.get((d, k), "N/A") for d in dates]) for k in keys]
        table("Field", header_dates(dates), rows)
    with st.expander("Original provider data · unscaled"):
        st.caption("Original yfinance labels and values before mapping. Includes all returned dates. Amounts and shares are in individual units.")
        raw = book.source.frames[kind].copy()
        raw.columns = [f"{i+1} · {str(c)[:10]}" for i, c in enumerate(raw.columns)]
        st.dataframe(raw, width="stretch", height=380)


def ratio_table(book, dates, values):
    if not book.industrial:
        if book.sector == "Insurance":
            st.info("Insurance view · Underwriting, claims, solvency and combined ratios are unavailable without insurer disclosures.")
        else:
            st.info("Sector view · Industrial leverage and working-capital measures are excluded. Regulatory ratios require explicit disclosures.")
    st.caption("Hover over a metric for its formula. Period returns and turnover are not annualised. "
               "Price multiples require compatible period-end prices and reporting units.")
    sample = values[dates[-1]]
    for group in dict.fromkeys(item.group for item in sample.values()):
        rows = []
        for name, result in sample.items():
            if group != result.group:
                continue
            label = name if result.unit in ("%", "×") else f"{name} ({result.unit})"
            rows.append((label, result.formula, [fmt(values[d][name].value, book, result.unit) for d in dates]))
        with st.expander(group, expanded=True):
            table("Ratio", header_dates(dates), rows)
    with st.expander("All formulas"):
        for name, item in sample.items():
            st.write(f"**{name}** · {item.formula}")


def growth_table(book, dates, values):
    st.caption("Uses exact calendar endpoints, including earlier observations outside the display window. "
               "A three-year CAGR needs observations three years apart.")
    for mode, fields in values[dates[-1]].items():
        rows = [(LABELS[k], "", [fmt(values[d][mode][k], book, "%", True) for d in dates]) for k in fields]
        with st.expander(mode, expanded=True):
            table(mode, header_dates(dates), rows)


def checks(book, dates):
    items = [c for c in book.checks if c.date in dates]
    mismatches = [c for c in items if c.status == "Source difference"]
    incomplete = sum(c.status == "Incomplete" for c in items)
    with st.expander(f"Accounting checks · {len(mismatches)} differences · {incomplete} incomplete"):
        st.caption("Differences compare provider fields with reconstructed values. Check the reporting basis and adjustments in the filing. No figures are corrected automatically.")
        if book.issues:
            for issue in dict.fromkeys(book.issues):
                st.write(issue)
        rows = []
        for c in sorted(items, key=lambda c: (c.status != "Source difference", -c.date.value)):
            unit = book.source.currency if c.name == "Basic EPS" else book.unit
            rows.append((c.name, c.detail, [c.date.strftime("%d %b %Y"), c.status, fmt(c.actual, book, unit),
                                             fmt(c.expected, book, unit), fmt(c.tolerance, book, unit), c.detail]))
        table("Check", ["Period", "Result", "Reported", "Calculated", "Tolerance", "Details"], rows)


def findings(flags, end, book):
    st.caption(f"Review through {end:%d %b %Y}. Trends use consecutive reported periods, including earlier observations. "
               "These checks are screening prompts. One result cannot establish financial weakness.")
    if not flags:
        st.info("No rules triggered on the available inputs. Missing values can limit the checks.")
    for flag in flags:
        st.html(f"""<article class="panel fin-flag">
            <span class="severity {flag.severity.lower()}">{flag.severity}</span>
            <strong>{escape(flag.metric)}</strong>
            <p>{escape(flag.trigger)}</p><small>{escape(flag.history)}</small>
            <p>{escape(flag.implication)}</p></article>""")


def insights(notes):
    st.caption("Rule-based comparisons of consecutive periods. No causes or forward estimates are inferred.")
    for group, entries in notes.items():
        text = "".join(f"<li>{escape(entry)}</li>" for entry in entries)
        st.html(f'<section class="panel fin-notes"><h3>{group}</h3><ul>{text or "<li>No supported observation for this period.</li>"}</ul></section>')


def overview(book, dates, results, changes, suffix):
    end = dates[-1]
    main = "nii" if book.sector in ("Bank", "NBFC / credit") else "revenue"
    kpis = [(main, "Net interest income" if main == "nii" else "Revenue"),
            ("profit", "Net profit"), ("ROE", "Return on equity"), ("eps", "Basic EPS")]
    pieces = []
    mode = "YoY" if book.annual else "Quarterly YoY"
    for key, name in kpis:
        unit = "%" if key == "ROE" else fact_unit(key, book)
        value = results[end][key].value if key == "ROE" else book.rows[end].get(key)
        delta = changes[end][mode].get(key)
        color = ("up" if delta > 0 else "down" if delta < 0 else "") if isinstance(delta, float) else ""
        hint = fmt(delta, book, "%", True) + " YoY" if isinstance(delta, float) else delta or unit
        if key == "ROE":
            prior = results.get(previous(end, 12), {}).get(key)
            if prior and isinstance(prior.value, float) and isinstance(value, float):
                diff = value - prior.value
                hint = f"{diff:+.2f} pp YoY"
                color = "up" if diff > 0 else "down" if diff < 0 else ""
            else:
                hint = "Period return"
        pieces.append(f'<div class="panel"><small>{name}</small><strong>{fmt(value, book, unit)}</strong>'
                      f'<span class="{color}">{escape(hint)}</span></div>')
    st.html('<div class="fin-kpis">' + "".join(pieces) + "</div>")
    with st.container(key="finplot"):
        options = list(CHARTS if book.industrial else FINANCIAL)
        if book.sector == "Insurance":
            options.remove("Earnings and interest income")
            options.insert(0, options.pop(options.index("Net profit")))
        chart = st.selectbox("Financial chart", options, key=f"graph_{suffix}", label_visibility="collapsed")
        fig = figure(book, dates, results, changes, chart)
        if fig.data:
            st.plotly_chart(fig, theme=None, key=f"chart_{suffix}_{chart}", config={"displaylogo": False})
            st.caption("Only numeric observations are plotted. Missing or non-meaningful values are omitted.")
        else:
            st.info("No comparable observations for this chart. Choose another measure or period.")
    headline = [main, "profit", "eps", "assets", "equity"]
    if book.industrial:
        headline.extend(["ebitda", "debt", "cfo", "fcf"])
    statement_table(book, dates, headline, book.unit)


@st.fragment
def analysis(snapshot):
    with st.container(horizontal=True, vertical_alignment="center", horizontal_alignment="distribute"):
        st.html('<h2 class="fin-title">Fundamentals</h2>', width="content")
        choice = st.segmented_control("Period type", ["Annual", "Quarterly"], default="Annual",
                                      required=True, label_visibility="collapsed", key="frequency")
    freq = "yearly" if choice == "Annual" else "quarterly"
    suffix = f"{snapshot.symbol}_{freq}"
    with st.spinner(f"Loading {choice.lower()} statements for {snapshot.symbol}…"):
        source = statements.fetch(snapshot, freq)
        st.session_state[f"reporting_unit_{snapshot.symbol}_{freq}"] = source.currency
        book = normalize(source, snapshot.info, snapshot.daily)
    if not book.rows:
        st.warning(" ".join(dict.fromkeys(book.issues)) or "No usable periods were returned.")
        return
    validate(book)
    results = {d: ratios(book, d) for d in book.dates}
    changes = {d: growth(book, d) for d in book.dates}
    with st.container(horizontal=True, vertical_alignment="center"):
        end = st.selectbox("Through", book.dates[::-1], format_func=lambda d: d.strftime("%d %b %Y"),
                           key=f"end_{suffix}", width=180)
        all_dates = [d for d in book.dates if d <= end]
        size = min(len(all_dates), 10 if book.annual else 8)
        count = st.selectbox("Periods shown", list(range(size, 0, -1)), key=f"count_{suffix}_{size}", width=140)
        st.html(f'<div class="fin-source">{escape(book.sector)} · {escape(book.unit)} · '
                f'Basis: {escape(book.basis)}<br>Yahoo Finance via yfinance · Statements retrieved '
                f'{source.fetched:%d %b %Y, %H:%M IST}</div>')
    dates = all_dates[-count:]
    st.caption(f"{choice} figures through {end:%d %b %Y} · Per share in {source.currency} · "
               "N/A = missing or incompatible inputs. Not meaningful = unsuitable denominator or comparison.")
    if book.issues:
        st.warning(" · ".join(dict.fromkeys(book.issues[:2])) + " See accounting checks for details.")
    missing = [kind for kind, fields in SCHEMA.items() if not any(k in book.rows[end] for k in fields)]
    if missing and not book.issues:
        st.caption(f"No mapped {', '.join(missing)} figures for {end:%d %b %Y}. Earlier dates may have more coverage.")
    if source.currency != "INR":
        st.info("Reporting currency differs from the INR listing. Source currency retained. Price-based multiples withheld.")
    if not book.annual:
        st.caption("Quarterly flows and returns cover one quarter. Seasonal movements may affect consecutive comparisons.")
    if any("Calculated" in book.origins.get((d, "ebitda"), "") for d in dates):
        st.caption("EBITDA uses reported figures where supplied. Otherwise it is explicitly calculated from EBIT and income-statement D&A.")
    tabs = st.tabs(TABS, key="fundamental_tabs", on_change="rerun")
    for i, tab in enumerate(tabs):
        if not tab.open:
            continue
        with tab:
            if i == 0:
                overview(book, dates, results, changes, suffix)
            elif i <= 3:
                statement(book, dates, list(SCHEMA)[i-1])
            elif i == 4:
                ratio_table(book, dates, results)
            elif i == 5:
                growth_table(book, dates, changes)
            else:
                flags, notes = review(book, results, end)
                if i == 6:
                    findings(flags, end, book)
                else:
                    insights(notes)
    checks(book, dates)


def render(symbol, name, data):
    with st.container(key="workspace"):
        if data is not None and data.symbol != symbol:
            st.error("Listing changed. Refresh to retrieve matching data.")
            return
        st.html(dashboard.identity(symbol, name, data))
        if data is None:
            st.info("Demo mode · Financial statements require a connected private session.")
        else:
            analysis(data)
