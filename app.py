"""Local entry point for EquityLens AI."""

from pathlib import Path

import streamlit as st

from equitylens.data import provider, statements
from equitylens.data.directory import CATALOG, PROVENANCE, STARTERS, search_label, lookup, preferred
from equitylens.ui import dashboard as ui
from equitylens.ui import ownership, technicals, news, valuation, health, reports
from equitylens.data import news as news_data
from equitylens.ui.chart import render_chart
from equitylens.ui.intelligence import panel
from equitylens.ui.preferences import settings, methodology, presentation_locked
from equitylens.ui.valuation import annual
from equitylens.analytics.ratios import ratios
from equitylens.ui.research import value
from equitylens.ui.fundamentals import render as fundamentals
from equitylens.ui.dashboard import MODULES, icon as svg_image

ASSETS = Path(__file__).parent / "assets"


def navigate(section: str) -> None:
    st.session_state.section = section


def sidebar(section: str) -> None:
    with st.sidebar:
        mark = svg_image((ASSETS / "mark.svg").read_text(encoding="utf-8"))
        st.html(f"""
            <div class="brand">{mark}<div>EquityLens <b>AI</b>
            <small>Equity research</small></div></div>
            <div class="eyebrow nav-label">Workspace</div>
        """)
        for title, (icon, _) in MODULES.items():
            st.button(
                title, key=f"nav_{icon}", icon=f":material/{icon}:",
                type="primary" if title == section else "secondary",
                width="stretch", on_click=navigate, args=(title,),
            )
        if presentation_locked():
            st.session_state.demo = True
            st.info("Offline presentation · no market data or external AI")
        else:
            st.toggle("Demo mode", value=st.query_params.get("demo") == "1", key="demo")
        st.caption("Developed by Akshit Kumar")


def select_result(symbol):
    st.session_state.company = symbol


def resolve_selection():
    # Streamlit commits typed text separately from a click on a menu option.
    query = st.session_state.company
    if query:
        exact, _ = lookup(query)
        symbol = preferred(exact)
        if symbol:
            select_result(symbol)


def directory(demo):
    # Render the search before any provider I/O, even during an outage.
    names = STARTERS.copy()
    if not demo:
        names.update(st.session_state.setdefault("discovered", {}))
    return names


def select_company(demo, names):
    active = st.session_state.setdefault("active_symbol", "TCS.NS")
    with st.container(key="topbar", horizontal=True, vertical_alignment="center"):
        query = st.selectbox(
            "Find an Indian company or symbol", list(names),
            format_func=lambda code: search_label(code, names), key="company",
            label_visibility="collapsed", icon=":material/search:",
            placeholder="Company, ticker or BSE code", index=None,
            filter_mode="contains", accept_new_options=True, on_change=resolve_selection,
        )
        status = "Offline demo" if demo else "NSE & BSE"
        st.html(f'<div class="status"><span class="local"><i></i>{status}</span></div>', width="content")
        refresh = not demo and st.button("Refresh", icon=":material/refresh:", key="refresh",
                                         help="Reload this listing")
    if not query and active not in names:
        st.info("This listing is outside the offline directory. Search for a different company.")
        return None
    query = (query or active).strip()
    symbol = query.upper()
    if symbol not in names:
        exact, suggested = lookup(query)
        resolved = preferred(exact)
        if resolved:
            symbol = resolved
        else:
            hits = exact or suggested
            issue = ""
            if not exact and not demo:
                if refresh:
                    provider.search.clear(query)
                with st.spinner("Checking additional Indian listings…"):
                    found, issue = provider.search(query)
                for code, name in found.items():
                    if code not in names:
                        st.session_state.discovered[code] = name
                        names[code] = name
                if symbol in found:
                    return symbol
                hits = list(dict.fromkeys([*found, *hits]))[:12]
            if not hits:
                st.warning(issue or "No matching listing in the offline directory. Check the name, ticker or exchange.")
                return None
            st.caption("Choose a listing and exchange." if exact else "Possible matches · check the ticker and exchange.")
            for code in hits:
                st.button(search_label(code, names), key=f"hit_{code}", on_click=select_result, args=(code,))
            return None
    if refresh:
        statements.invalidate(symbol)
        previous_name = st.session_state.get("active_name", names[symbol]) if symbol == active else names[symbol]
        news_data.feed.clear(symbol, previous_name)
        news_data.calendar.clear(symbol)
        provider.snapshot.clear(symbol)
        st.session_state.pop("report_buffers", None)
    return symbol


def workspace(section, symbol, name, data, names):
    info = data.info if data else {}
    name = info.get("longName") or info.get("shortName") or name
    if section == "Settings":
        settings()
        return
    if section == "Methodology":
        methodology()
        return
    if section in ("AI Research Assistant", "Research Reports"):
        with st.container(key="workspace"):
            st.html(ui.identity(symbol, name, data))
            if section == "Research Reports":
                reports.render(data, name)
            else:
                panel(data, name)
        return
    if section == "Fundamentals":
        fundamentals(symbol, name, data)
        return
    with st.container(key="workspace"):
        if section != "Overview":
            st.html(ui.identity(symbol, name, data))
            if not data:
                st.caption(f"{section} · Offline demo · A connected private session is required for sourced data.")
                return
            st.caption(f"{section} · Yahoo Finance via yfinance · May be delayed · "
                       f"Retrieved {data.fetched:%d %b %Y, %H:%M:%S} IST · Local use only")
            for issue in data.warnings:
                st.warning(issue)
            if section == "Technical Analysis":
                technicals.render(data)
            elif section == "News & Events":
                news.render(data, name)
            elif section == "Valuation":
                valuation.render(data)
            elif section == "Peer Comparison":
                valuation.render_peers(data, names)
            elif section in ("Financial Health", "Risk Analysis", "Research Summary"):
                health.render(section, data, name)
            else:
                ownership.render(data, name)
            return
        main_panel, assistant_panel = st.columns([2.85, 1], gap="medium")
        with main_panel:
            st.html(ui.identity(symbol, name, data))
            if data:
                st.caption(f"Yahoo Finance via yfinance · May be delayed or end of day · "
                           f"Retrieved {data.fetched:%d %b %Y, %H:%M:%S} IST · Local use only")
                for issue in data.warnings:
                    st.warning(issue)
            else:
                listing = CATALOG.get(symbol)
                details = [listing.sector, listing.bse_code, listing.isin] if listing else []
                st.caption(" · ".join(["Directory only", *filter(None, details), PROVENANCE]))
                st.caption("Offline demo · Listing status can change. Financial data, AI and downloads require a private session.")
            book = annual(data) if info.get("financialCurrency") else None
            kpis = {}
            if book and book.dates:
                day = book.dates[-1]
                measures = ratios(book, day)
                for label, unit in [("P/B", "×"), ("ROCE", "%")]:
                    metric = measures.get(label)
                    kpis[f"{label} · FY {day:%b %y}"] = value(metric.value, unit) if metric else "—"
            with st.container(key="marketplace"):
                chart, metrics = st.columns([2.25, 1])
                with chart:
                    if data:
                        with st.container(key="history"):
                            render_chart(data)
                    else:
                        st.html(ui.preview_chart())
                with metrics:
                    st.html(ui.market_panel(info, kpis))
            st.html(ui.trading(data))
            if data:
                health.overview(data, name, book)
                st.html(ui.profile(info))
        with assistant_panel:
            panel(data, name, compact=True)


def main():
    st.set_page_config(page_title="EquityLens AI", page_icon="📊", layout="wide")
    st.html(ASSETS / "theme.css")
    section = st.session_state.setdefault("section", "Overview")
    sidebar(section)
    demo = st.session_state.demo
    names = directory(demo)
    symbol = select_company(demo, names)
    if symbol and symbol != st.session_state.active_symbol:
        st.session_state.active_symbol = symbol
        st.session_state.pop("report_buffers", None)
    if section in ("Settings", "Methodology"):
        workspace(section, symbol, "", None, names)
        return
    if symbol is None:
        return
    content = st.empty()
    content.empty()
    data = None
    if not demo:
        with st.spinner(f"Loading {symbol} prices and company profile…"):
            data = provider.snapshot(symbol)
        if data.symbol != symbol:
            st.warning("The provider returned another listing. Data withheld.")
            return
    info = data.info if data else {}
    st.session_state.active_name = info.get("longName") or info.get("shortName") or names[symbol]
    with content.container():
        workspace(section, symbol, names[symbol], data, names)


if __name__ == "__main__":
    main()
