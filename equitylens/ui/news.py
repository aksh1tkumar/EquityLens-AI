"""Company news, transparent tone rules and event dates."""

from html import escape
import pandas as pd
import plotly.express as px
import streamlit as st

from equitylens.data import news
from equitylens.ui.research import plot, cards

TONES = {"Positive": "#39e7ac", "Negative": "#ff7891", "Neutral": "#86a9d1", "Uncertain": "#bc9aff"}


def charts(rows):
    df = pd.DataFrame(rows)
    df["Day"] = df.time.dt.date
    counts = df.tone.value_counts()
    cards("Headline sentiment", {"Analysed": len(df), **{k: counts.get(k, 0) for k in TONES}},
          "Local keyword rules describe wording. They cannot predict returns or verify a report.")
    with st.expander("Sentiment and volume charts", expanded=True):
        opts = dict(color="tone", color_discrete_map=TONES)
        a, b = st.columns(2)
        with a:
            plot(px.pie(df, names="tone", hole=.68, **opts), "Article mix", "tone")
            plot(px.histogram(df, x="category", **opts), "Articles by category", "categories")
        with b:
            daily = df.groupby(["Day", "tone"]).size().rename("Articles").reset_index()
            plot(px.line(daily, x="Day", y="Articles", markers=True, **opts), "Daily sentiment counts", "dailytone")
            plot(px.bar(df.groupby("Day").size().rename("Articles").reset_index(), x="Day", y="Articles",
                        color_discrete_sequence=["#ac9aff"]), "News volume", "volume_news")


@st.fragment
def render(data, name):
    symbol = data.symbol
    mode = st.segmented_control("News & Events", ["News feed", "Corporate calendar"], default="News feed", required=True)
    if mode == "Corporate calendar":
        raw, issue = news.calendar(symbol)
        if issue:
            st.warning(issue)
        items = news.events(data, raw)
        st.caption("IST dates · Issuer notices take priority. Verify provider dates before relying on them. "
                   "Estimated windows show possible dates for a single release. Yahoo calendar cache up to six hours.")
        for label, future in [("Upcoming", True), ("Past events", False)]:
            st.subheader(label)
            rows = [r for r in items if (r[0] >= data.fetched.date()) == future]
            if rows:
                st.dataframe(pd.DataFrame(rows, columns=["Date", "Event", "Status", "Source"]),
                             column_config={"Source": st.column_config.LinkColumn(display_text="Open source ↗")},
                             hide_index=True, width="stretch")
            else:
                st.caption("No dated disclosures available.")
        st.caption("Board, AGM, buyback and bonus coverage is limited. A split factor alone does not identify a bonus.")
        return
    records, stamp, issue = news.feed(symbol, name)
    st.caption(f"Yahoo Finance and available issuer RSS · Checked {stamp:%d %b %Y %H:%M} IST · Latest first · "
               "Filtered headlines from a limited feed. Missing reports do not establish absence of events.")
    if issue:
        st.warning(issue)
    if not records:
        st.info("No attributable company headlines available. Try the corporate calendar.")
        return
    with st.container(horizontal=True):
        query = st.text_input("Find keywords", key="keywords_" + symbol)
        categories = st.multiselect("Category", sorted({r["category"] for r in records}), key="cats_" + symbol)
        dates = st.date_input("Publication dates", (records[-1]["time"].date(), stamp.date()), key="dates_" + symbol)
    rows = [r for r in records if len(dates) == 2 and dates[0] <= r["time"].date() <= dates[1]
            and (not categories or r["category"] in categories)
            and query.lower() in (r["title"] + " " + r["summary"]).lower()]
    if not rows:
        st.info("No matches in this selection. Check both date endpoints.")
        return
    charts(rows)
    st.subheader("Latest developments")
    for r in rows:
        content = escape(r["summary"])
        notes = "".join(f"<p>{escape(s)}</p>" for s in r["implications"])
        st.html(f"""<section class="panel dispatch">
        <small>{escape(symbol)} · {escape(r["publisher"])} · {r["time"]:%d %b %Y %H:%M} IST · {r["category"]}</small>
        <h3><a href="{escape(r['link'])}" target="_blank" rel="noopener noreferrer">{escape(r["title"])} ↗</a></h3>
        <p>{content}</p><strong style="color:{TONES[r['tone']]}">{r['tone']}</strong> · {r['reason']} · {escape(r['keywords'] or 'No keywords')}
        {('<details><summary>Possible implications · Research questions</summary>'+notes+'</details>') if notes else ''}
        </section>""")
