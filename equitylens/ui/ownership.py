"""Ownership display. Uploaded data never enters shared caches or network requests."""

from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from equitylens.analytics.ownership import COUNTS, LABELS, PARTS, changes, observations
from equitylens.data.disclosures import issuer_history, normal, read_upload, template
from equitylens.data.market import number
from equitylens.ui.formatting import indian

COLORS = dict(zip(LABELS, ["#36dfac", "#a998ff", "#6784a8", "#75b8ff", "#ffb56a",
                           "#e090fe", "#78e4df", "#8999de", "#c4da8c", "#ff8296"]))


def active(symbol, name, deals=False):
    entry = st.session_state.get(("deals_" if deals else "stakes_") + symbol)
    if entry is not None and entry[0] == normal(name):
        return entry[1], "Manual upload · Unverified"
    if deals:
        return pd.DataFrame(), ""
    history = issuer_history(symbol, name)
    return history, "TCS issuer filings · Local archive" if not history.empty else ""


def fmt(value, key, change=False):
    if pd.isna(value):
        return "—"
    sign = "+" if change and value > 0 else ""
    digits = 0 if key in COUNTS else 4 if key == "government" else 2
    return sign + indian(value, digits) + ("" if key in COUNTS else " pp" if change else "%")


def snapshot(frame, origin):
    if frame.empty:
        return ('<section class="panel pulse"><h3>Shareholding</h3><small>Quarterly filing unavailable. '
                'Import a disclosure in Ownership.</small></section>')
    last = frame.iloc[-1]
    tiles = "".join(f'<div><small>{LABELS[k]}</small><strong>{fmt(last[k], k)}</strong></div>'
                    for k in PARTS + ["fpi", "dii", "pledged"])
    lines = []
    for period, label in [(1, "QoQ"), (4, "YoY")]:
        diff = changes(frame, period).iloc[-1]
        lines.append(label + " · " + " / ".join(f"{LABELS[k]} {fmt(diff[k], k, True)}" for k in ("fpi", "dii")))
    return f"""<section class="panel pulse"><div class="label-line"><h3>Shareholding</h3>
      <small>{last.name:%d %b %Y} · {origin}</small></div>
      <div class="pulse-grid">{tiles}</div>
      <small>{' &nbsp; · &nbsp; '.join(lines)} · pp = percentage points</small>
      <small>FPI and DII are included in public. Changes alone do not establish trades.</small></section>"""


def summary(symbol, name):
    return snapshot(*active(symbol, name))


def upload(symbol, name, deals):
    label = "transactions" if deals else "shareholding"
    key = ("deals_" if deals else "stakes_") + symbol
    with st.expander(f"Import {label}"):
        st.caption("Local session only · CSV, one values-only XLSX sheet or a JSON array of objects. "
                   "Keep the template headings and company details. Enter dates as YYYY-MM-DD and cite each source.")
        if deals:
            st.caption("All fields required. Use Bulk, Block, Insider or Promoter and INR per share. Up to 500 rows.")
        else:
            st.caption("Use 1–8 quarter ends. Enter percentages as numbers from 0 to 100. Promoter, public and other "
                       "must total 100%. Leave unknown details blank. Pledged is a percentage of the promoter stake. "
                       "Shares and float are whole counts. Public includes FPI, DII, public government and retail. "
                       "DII includes mutual funds and insurance.")
        st.download_button(f"Download {label} template", template(symbol, name, deals),
                           f"{symbol}-{label}.csv", "text/csv", on_click="ignore")
        version = st.session_state.get(key + "_version", 0)
        file = st.file_uploader(f"Choose {label} file", type=["csv", "xlsx", "json"],
                                key=f"file_{key}_{version}", max_upload_size=1)
        if file and st.button(f"Validate and use {label}", key="use_" + key):
            try:
                frame = read_upload(file.getvalue(), Path(file.name).suffix, symbol, name, deals)
            except ValueError as exc:
                st.error(str(exc) + " Active data unchanged.")
            else:
                st.session_state[key] = (normal(name), frame)
                st.session_state[key + "_version"] = version + 1
                st.rerun()
        if key in st.session_state and st.button(f"Remove uploaded {label}", key="remove_" + key):
            del st.session_state[key]
            st.session_state[key + "_version"] = version + 1
            st.rerun()


def plot(fig, title, key, ylabel=""):
    fig.update_layout(title=dict(text=title, font_size=15, x=.02), height=330,
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      margin=dict(l=14, r=14, t=52, b=14), font=dict(size=12, color="#cbd6ea"),
                      legend=dict(orientation="h", y=-.15), hoverlabel_bgcolor="#16213a")
    fig.update_yaxes(ticksuffix=(" " + ylabel) if ylabel else "", automargin=True, gridcolor="#243248", zerolinecolor="#556485")
    fig.update_xaxes(type="category", showgrid=False, automargin=True)
    st.plotly_chart(fig, key=key, theme=None, config={"displaylogo": False})


def donut(row):
    fig = go.Figure(go.Pie(labels=[LABELS[k] for k in PARTS], values=[row[k] for k in PARTS],
                           sort=False, direction="clockwise", hole=.72, textinfo="none",
                           marker=dict(colors=[COLORS[k] for k in PARTS]),
                           hovertemplate="%{label} · %{value:.2f}%<extra></extra>"))
    fig.add_annotation(text=f"{row.name:%b %Y}<br>{sum(row[k] for k in PARTS):.2f}%", showarrow=False, font_size=16)
    plot(fig, "Ownership mix", "distribution")


def trend(frame, columns, title, key, mode="line"):
    fig = go.Figure()
    quarters = pd.date_range(frame.index.min(), frame.index.max(), freq="QE")
    data = frame.reindex(quarters)
    unit = "pp" if mode == "delta" else "%"
    for col in columns:
        if data[col].notna().any():
            params = dict(x=quarters.strftime("%b %Y"), y=data[col], name=LABELS[col],
                          marker_color=COLORS[col], hovertemplate="%{x} · %{y:.2f} " + unit)
            if mode == "line":
                fig.add_trace(go.Scatter(**params, mode="lines+markers", connectgaps=False))
            else:
                fig.add_trace(go.Bar(**params))
    if not fig.data:
        st.caption(title + " · Insufficient disclosed data")
        return
    fig.update_layout(barmode="stack" if mode == "stack" else "group", hovermode="x unified")
    plot(fig, title, key, unit)


def overview(frame, origin):
    last = frame.iloc[-1]
    st.caption(f"{origin} · {frame.index[0]:%d %b %Y} – {last.name:%d %b %Y} · "
               f"{len(frame)} disclosures · Missing quarters stay blank. Original sources appear below.")
    with st.container(border=True):
        left, right = st.columns([1, 1.6])
        with left:
            donut(last)
        with right:
            trend(frame, ["fpi", "dii", "mutual_funds"], "Institutional holdings", "institution")
    for key, label, start, end, value in observations(frame):
        flag = " · Large change" if abs(value) >= 1 and key != "pledged" else ""
        st.write(f"{LABELS[key]} {value:+.2f} pp {label} · {start:%b %Y} to {end:%b %Y}{flag}")
    st.caption("A large institutional move is at least 1 percentage point. Issuance, buybacks and other corporate "
               "actions can also change percentages. Pledging uses the promoter stake as its denominator.")
    a, b = (changes(frame, n).iloc[-1] for n in (1, 4))
    rows = [(label, fmt(last[k], k), fmt(a[k], k, True), fmt(b[k], k, True)) for k, label in LABELS.items()]
    st.dataframe(pd.DataFrame(rows, columns=["Holding", "Latest", "QoQ", "YoY"]), width="stretch",
                 hide_index=True, height="content")
    st.caption("Only promoter group, public and other are additive. Public includes institutional holdings, "
               "retail and public government holdings. Funds and insurance are within DII. — means unavailable.")


def transactions(symbol, name):
    deals, origin = active(symbol, name, True)
    st.caption("Automatic bulk, block, insider and promoter transaction feeds unavailable. "
               "An absent record does not establish that no deals occurred.")
    upload(symbol, name, True)
    if not deals.empty:
        st.write(origin + " · Price in INR per share · Value calculated as shares × price in INR")
        st.dataframe(deals, hide_index=True, width="stretch")


def render(data, name):
    symbol = data.symbol
    outstanding = number(data.info.get("sharesOutstanding"), positive=True)
    free = number(data.info.get("floatShares"), positive=True)
    if free and outstanding and free > outstanding:
        free = None
    st.caption(f"Yahoo Finance profile · Outstanding shares {indian(outstanding, 0)} · "
               f"Float shares {indian(free, 0)} · Reporting date unconfirmed. Excluded from quarterly calculations.")
    upload(symbol, name, False)
    frame, origin = active(symbol, name)
    st.html(snapshot(frame, origin))
    holdings, trends, deals = st.tabs(["Shareholding", "Quarterly history", "Major transactions"],
                                     key=f"owners_tabs_{symbol}", on_change="rerun")
    if frame.empty:
        with holdings:
            st.info("No verified quarterly archive for this listing. General institutional totals cannot identify FPI or DII.")
        with trends:
            st.caption("Quarterly history unavailable.")
    else:
        if holdings.open:
            with holdings:
                overview(frame, origin)
        if trends.open:
            with trends:
                st.caption(f"{origin} · Percentage-point changes require matching dates. Chart gaps indicate missing data.")
                for i, pair in enumerate([
                    [(PARTS, "Historical composition", "stack"), (["promoter"], "Promoter group", "line")],
                    [(["fpi", "dii"], "Institutional change · QoQ", "delta"), (["pledged"], "Pledged promoter stake", "line")],
                    [(["fpi", "dii", "public"], "Quarterly comparison · Overlapping groups", "group"),
                     (["fpi", "dii"], "Institutional change · YoY", "annual")],
                ]):
                    grid = st.columns(2)
                    for j, (cols, title, mode) in enumerate(pair):
                        with grid[j]:
                            base = changes(frame, 4 if mode == "annual" else 1) if mode in ("annual", "delta") else frame
                            trend(base, cols, title, f"history_{i}_{j}", "delta" if mode == "annual" else mode)
                st.caption("Percentages of equity except pledged (% of promoter stake), outstanding and float (shares).")
                st.dataframe(frame[list(LABELS)].rename(columns=LABELS).sort_index(ascending=False), width="stretch")
        with st.expander("Original quarterly sources", expanded=True):
            if origin.startswith("Manual"):
                st.dataframe(frame[["source"]], width="stretch")
            else:
                st.caption("Tata Consultancy Services · Shareholding pattern, Tables I–III and pledge declaration. "
                           "Retail covers resident individuals holding up to ₹2 lakh in nominal share capital.")
                for q, source in frame.source.items():
                    st.markdown(f"[{q:%d %b %Y} · TCS filing ↗]({source})")
    if deals.open:
        with deals:
            transactions(symbol, name)
