"""Health, risk and integrated evidence presentation."""

from html import escape

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from equitylens.analytics.health import assess, risks
from equitylens.analytics.peers import comparison, metrics
from equitylens.analytics.summary import build
from equitylens.data import news
from equitylens.ui import ownership, technicals
from equitylens.ui.formatting import money
from equitylens.ui.research import cards, plot, value
from equitylens.ui.valuation import annual, report


def saved(book, label):
    record = st.session_state.get(label + "_" + book.source.symbol)
    if record and book.dates and record[:2] == (book.dates[-1], book.source.fetched):
        return record[2:]


def show_score(score):
    total = score["total"]
    cards("Financial health · Experimental", {"Score / 100": value(total, "", 1),
          "Classification": score["label"], "Coverage": value(score["coverage"], "%", 0)},
          "Educational framework only. No credit or investment rating and no probability of future returns.")
    if total is None:
        st.info("Total withheld. Requires comparable industrial accounts, 80% overall coverage and half of each category. "
                "Financial institutions have a restricted scorecard.")
    left, right = st.columns([1, 1.2])
    with left:
        groups = score["scores"]
        fig = go.Figure(go.Bar(y=list(groups), x=list(groups.values()), orientation="h",
                               marker_color=["#39e7ac", "#ac9aff", "#7cbbff", "#4ed1ce", "#eba977"],
                               text=[value(x, "", 1) for x in groups.values()], textposition="auto"))
        fig.update_xaxes(range=[0, 20])
        fig.update_yaxes(automargin=True, tickmode="array", tickvals=list(groups),
                         ticktext=[f"{k} · {value(v, '', 1)}" for k, v in groups.items()])
        plot(fig, "Points by category · 20 each", "health_points")
    with right:
        for title, names in [("Full credit", score["strengths"]), ("No credit against benchmark", score["weaknesses"]),
                             ("Partial credit", [x["Metric"] for x in score["breakdown"] if x["Credit %"] == 50])]:
            st.markdown(f"**{title}**")
            st.write(" · ".join(names) or "No supported observations")
    st.caption("Higher or lower describes the preferred direction. Within 5% of the reference earns half credit. "
               "Annual amounts use the reporting unit above. See Methodology → Health and risk for exceptions and coverage.")
    st.dataframe(pd.DataFrame(score["breakdown"]), width="stretch", hide_index=True, height=470)
    st.caption("Historical scores withheld because original publication-time snapshots are unavailable.")


def show_risk(result):
    df = pd.DataFrame(result)
    cards("Risk analysis", {level: int((df.Level == level).sum()) for level in
          ("High", "Moderate", "Low", "Insufficient information")},
          "Review thresholds are screens. Missing evidence cannot establish low risk. Counts refer to risk categories.")
    st.dataframe(df, width="stretch", hide_index=True, height="content")
    for r in result:
        if r["Level"] == "High":
            st.html(f'<section class="panel dispatch"><h3>{r["Category"]}</h3>{escape(r["Evidence"])}'
                    f'<p>{r["Implication"]}</p><small>{escape(r["Source"])}</small></section>')


def summary(record, book, peer_rows):
    m = record["annual"]
    score = record["health"]
    cards("Research summary · Rule-based", {"Industry": record["industry"] or "—",
          "Health / 100": value(score["total"], "", 1), "Coverage": value(score["coverage"], "%"),
          "High screens": len(record["high"])}, "Derived from available records. No AI or personalised advice.")
    if record["business"]:
        with st.expander("Company overview"):
            st.text(record["business"])
    cards(f"Annual performance · {book.unit}", {k: value(m.get(k), suffix) for k, suffix in [
        ("Revenue", ""), ("Net profit", ""), ("Revenue growth", "%"), ("Profit growth", "%"),
        ("ROE", "%"), ("Debt / equity", "×")]}, "Growth compares the exact prior fiscal year.")
    t = record["market"]
    if t:
        cards(f"Market · Yahoo {t['date']:%d %b %Y}", {"Trend": t["trend"], "Close": money(t["Close"]),
              "Price change": value(t["Price change %"], "%"), "RSI": value(t["RSI"]),
              "Volatility": value(t["Volatility %"], "%"), "Relative volume": value(t["Relative volume"], "×")})
    owner = record["ownership"]
    if owner:
        st.html(f'<section class="panel dispatch"><h3>Ownership · {owner["date"]:%b %Y}</h3>'
                + " · ".join(f"{k.upper()} {value(owner['latest'][k], '%')} ({value(owner['change_pp'][k], ' pp')} QoQ)"
                             for k in ("promoter", "fpi", "dii"))
                + f'<small>{escape(owner["source"])} · Changes alone do not establish trades.</small></section>')
    else:
        st.caption("Quarterly ownership unavailable.")
    st.markdown("#### Valuation findings")
    st.write(" · ".join(f"{k} {value(m.get(k), '×')}" for k in ["P/E", "P/B", "EV / EBITDA"]))
    if record["valuation"]:
        price, wacc, terminal = record["valuation"]
        st.write(f"Session DCF {money(price)} per share · WACC {wacc:.2f}% · Terminal growth {terminal:.2f}%")
    else:
        st.caption("No completed DCF for this annual base. See Valuation for eligibility and assumptions.")
    if peer_rows:
        st.dataframe(pd.DataFrame(comparison(book.rows[book.dates[-1]], m, peer_rows)), hide_index=True)
    st.write("Strengths · " + (", ".join(score["strengths"]) or "Insufficient evidence"))
    st.write("No credit against benchmark · " + (", ".join(score["weaknesses"]) or "No supported flags"))
    st.markdown("#### Recent developments")
    st.caption(f"Feed checked {record['news_checked']:%d %b %Y %H:%M} IST · {record['news_issue']}")
    if record["news"]:
        for r in record["news"]:
            st.html(f'<section class="panel dispatch"><small>{escape(r["publisher"])} · {r["time"]:%d %b %Y} IST · {r["tone"]}</small>'
                    f'<h3><a href="{escape(r["link"])}" target="_blank" rel="noopener noreferrer">{escape(r["title"])} ↗</a></h3></section>')
    else:
        st.caption("No attributed matches available.")
    st.markdown("#### Major risks and research questions")
    if record["high"]:
        st.dataframe(pd.DataFrame(record["high"]), hide_index=True)
    for note in record["follow_up"]:
        st.text(note)
    st.write("Which filings or non-recurring items could change this assessment?")


def render(section, data, name, book=None):
    book = book or annual(data)
    report(book)
    peers = saved(book, "matches")
    rows = peers[0] if peers else []
    if section == "Financial Health":
        show_score(assess(book, rows))
        return
    prices = technicals.computed(data.symbol, data.daily)
    owners, origin = ownership.active(data.symbol, name)
    feed = news.feed(data.symbol, name)
    if section == "Risk Analysis":
        show_risk(risks(book, prices, owners, origin, feed[0], feed[1]))
        st.caption(feed[2] or "Regulatory screens use headline keywords. Consult News & Events for original links.")
        return
    record = build(data, book, prices, owners, origin, feed, rows, saved(book, "dcf"))
    summary(record, book, rows)


def overview(data, name, book=None):
    from equitylens.ui.dashboard import panel
    if not data.info.get("financialCurrency"):
        st.html(technicals.summary(technicals.computed(data.symbol, data.daily)) + ownership.summary(data.symbol, name))
        st.caption("Annual research unavailable for this listing.")
        return
    book = book or annual(data)
    feed = news.feed(data.symbol, name)
    prices = technicals.computed(data.symbol, data.daily)
    owners, origin = ownership.active(data.symbol, name)
    if book.dates:
        day = book.dates[-1]
        peers = saved(book, "matches")
        score = assess(book, peers[0] if peers else [])
        m = metrics(book, day)
        dcf = saved(book, "dcf")
        health = panel("Financial health", {"Experimental / 100": value(score["total"], "", 1),
                                            "Coverage": value(score["coverage"], "%"),
                                            "Assessment": score["label"]})
        results = panel("Key financials", {"Revenue": value(m.get("Revenue")), "Net profit": value(m.get("Net profit")),
                                         "ROE": value(m.get("ROE"), "%")})
        pricing = panel("Valuation", {"FY P/E": value(m.get("P/E"), "×"), "FY P/B": value(m.get("P/B"), "×"),
                                     "Session DCF": money(dcf[0]) if dcf else "—"})
        st.html(f'<div class="tiles">{health}{results}{pricing}</div>')
        st.caption(f"Yahoo · FY {day.date()} · {book.unit} · {book.basis} · Retrieved {book.source.fetched:%d %b %H:%M} IST. "
                   "Use Valuation to model a DCF and Peer Comparison to select industry benchmarks.")
        screens = risks(book, prices, owners, origin, feed[0], feed[1])
        high = [v["Category"] for v in screens if v["Level"] == "High"]
        missing = sum(v["Level"] == "Insufficient information" for v in screens)
        st.caption("Strengths · " + (", ".join(score["strengths"][:4]) or "Insufficient evidence")
                   + "  |  High risk screens · " + (", ".join(high) or "None triggered")
                   + f"  |  {missing} unevaluated")
    st.html(technicals.summary(prices) + ownership.snapshot(owners, origin))
    if not owners.empty and st.session_state.get("show_mix", True):
        with st.expander("Ownership distribution", on_change="rerun") as mix:
            if mix.open:
                ownership.donut(owners.iloc[-1])
    rows, stamp, issue = feed
    st.markdown("#### Latest developments")
    st.caption(f"News feed · Checked {stamp:%d %b %Y %H:%M} IST · {issue}")
    for r in rows[:3]:
        st.html(f'<section class="panel dispatch"><small>{escape(r["publisher"])} · {r["time"]:%d %b %Y} IST · {r["tone"]}</small>'
                f'<h3><a href="{escape(r["link"])}" target="_blank" rel="noopener noreferrer">{escape(r["title"])} ↗</a></h3></section>')
    if not rows:
        st.caption("No company-matched headlines available.")
