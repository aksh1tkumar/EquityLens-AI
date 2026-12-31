"""Local entry point for EquityLens AI."""

from pathlib import Path

import streamlit as st

from equitylens.data import provider, statements
from equitylens.data.directory import STARTERS, search_label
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


def directory(demo):
    names = STARTERS.copy()
    issues = []
    if not demo:
        with st.spinner("Loading NSE and BSE suggestions…"):
            for code in ("NSI", "BSE"):
                listings, issue = provider.featured(code)
                names.update(listings)
                if issue:
                    issues.append(issue)
    names.update(st.session_state.setdefault("discovered", {}))
    return names, issues


def select_company(demo, names):
    # Keep the last resolved listing independent of the editable search field.
    active = st.session_state.setdefault("active_symbol", "TCS.NS")
    with st.container(key="topbar", horizontal=True, vertical_alignment="center"):
        selected = st.selectbox(
            "Find an Indian company or symbol",
            list(names), format_func=lambda code: search_label(code, names), key="company",
            label_visibility="collapsed", icon=":material/search:",
            placeholder="Search by company, .NS or .BO ticker", index=None,
            filter_mode="contains",
            accept_new_options=not demo,
        )
        if not selected:
            selected = active
        status = "Offline demo" if demo else "NSE & BSE"
        st.html(f"""
            <div class="status">
            <span class="local"><i></i>{status}</span></div>
        """, width="content")
        if not demo and st.button("Refresh", icon=":material/refresh:", key="refresh", help="Reload this listing"):
            if selected in names:
                statements.invalidate(selected)
                news_data.feed.clear()
                news_data.calendar.clear(selected)
                if st.session_state.section in ("Technical Analysis", "Overview", "Research Reports"):
                    provider.benchmark.clear()
                provider.snapshot.clear(selected)
            else:
                provider.search.clear(selected)
    if selected in names:
        return selected
    if demo:
        return None
    with st.spinner("Finding Indian listings…"):
        hits, issue = provider.search(selected)
    if issue:
        st.warning(issue)
        return None
    st.session_state.discovered.update(hits)
    names.update(hits)
    if selected.upper() in hits:
        return selected.upper()
    st.caption("Choose the company and exchange to open its dashboard.")
    for code in hits:
        st.button(search_label(code, names), key=f"hit_{code}", on_click=select_result, args=(code,))
    return None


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
                st.caption("Offline demo · No financial data or network requests")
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
    names, issues = directory(demo)
    symbol = select_company(demo, names)
    if issues:
        st.caption("Limited suggestions. " + issues[0])
    if section in ("Settings", "Methodology"):
        workspace(section, symbol, "", None, names)
        return
    if symbol is None:
        return
    if symbol != st.session_state.active_symbol:
        st.session_state.active_symbol = symbol
        st.session_state.pop("report_buffers", None)
    content = st.empty()
    content.empty()
    data = None
    if not demo:
        with st.spinner(f"Loading {symbol} prices and company profile…"):
            data = provider.snapshot(symbol)
    with content.container():
        workspace(section, symbol, names[symbol], data, names)


if __name__ == "__main__":
    main()
