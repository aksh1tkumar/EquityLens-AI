"""Technical workspace, chart controls and overview summary."""

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

from equitylens.analytics.technical import compare, indicators, intraday_vwap, market_observations, signals
from equitylens.data import provider
from equitylens.data.market import ranges
from equitylens.ui.formatting import indian

GREEN, RED, PURPLE = "#38e8ad", "#ff718a", "#b49bff"
COLORS = [GREEN, PURPLE, "#fcb968", "#71baff", "#f68adc", "#bef488", "#83dada", "#9faafc"]
OVERLAYS = ["SMA 20", "SMA 50", "SMA 100", "SMA 200", "EMA 12", "EMA 26", "Bollinger", "Levels"]
PANELS = {"Volume": ["Volume"], "RSI": ["RSI"], "MACD": ["MACD", "Signal", "Histogram"],
          "Volatility": ["Volatility %"], "Drawdown": ["Drawdown %"], "OBV": ["OBV"],
          "Stochastic": ["%K", "%D"], "Directional": ["ADX", "+DI", "-DI"],
          "Benchmark": ["Stock", "Nifty 50"], "ATR": ["ATR"], "ROC": ["ROC %"]}


@st.cache_data(max_entries=32, ttl=300, show_spinner=False)
def computed(symbol, bars):
    return indicators(bars)


def show(value, unit=""):
    return "N/A" if pd.isna(value) else indian(value) + unit


def movement(last):
    price, vol = last["Price change %"], last["Volume change %"]
    if pd.isna(price) or pd.isna(vol):
        return "Insufficient observations for a price and volume comparison."
    relation = "rising" if vol > 0 else "falling" if vol < 0 else "unchanged"
    spike = " Unusual volume (at least 2× the prior 20-session mean)." if market_observations(last).get("volume_spike") else ""
    return f"Price {price:+.2f}% with {relation} volume ({vol:+.2f}%).{spike}"


def summary(df):
    if df.empty:
        return ""
    last = df.iloc[-1]
    votes = {r[0]: r[2] for r in signals(last)}
    items = [("Trend", votes["Trend"]), ("RSI · 14", show(last.RSI)), ("MACD", votes["MACD"]),
             ("SMA · 50 / 200", show(last["SMA 50"]) + " / " + show(last["SMA 200"])),
             ("Volatility · 20", show(last["Volatility %"], "%")), ("Relative volume", show(last["Relative volume"], "×"))]
    tiles = "".join(f"<div><small>{k}</small><strong>{v}</strong></div>" for k, v in items)
    return f"""<section class="panel pulse"><h3>Technical snapshot</h3><div class="pulse-grid">{tiles}</div>
        <small>Yahoo Finance · {last.name:%d %b %Y} IST · Daily bars may be incomplete. {movement(last)}</small></section>"""


def chart(frame, style, overlays, panels, comparison):
    panels = list(dict.fromkeys(panels))
    n = len(panels) + 1
    fig = make_subplots(rows=n, cols=1, shared_xaxes=True, vertical_spacing=.035 if n < 6 else .02,
                        row_heights=[3] + [1.35] * (n - 1))
    x = frame.index.tz_localize(None)
    colors = [GREEN if b >= a else RED for a, b in zip(frame.Open, frame.Close)]

    def line(name, y, color, i, dates=x, dash="solid"):
        fig.add_trace(go.Scatter(x=dates, y=y, name=name, mode="lines", connectgaps=False,
                                 line=dict(color=color, width=1.65, dash=dash),
                                 hovertemplate="%{y:,.2f}"), row=i, col=1)

    if style == "Candles":
        fig.add_trace(go.Candlestick(x=x, open=frame.Open, high=frame.High, low=frame.Low, close=frame.Close,
                                     increasing_line_color=GREEN, decreasing_line_color=RED, name="INR"), row=1, col=1)
    else:
        line("Close · INR", frame.Close, GREEN, 1)
    for key in overlays:
        if key == "Bollinger":
            for name in ("Upper band", "SMA 20", "Lower band"):
                if name not in overlays:
                    line(name, frame[name], "#8097d8", 1, dash="dot")
        elif key == "Levels":
            for name, color in [("Support", GREEN), ("Resistance", RED)]:
                line(name, frame[name], color, 1, dash="dash")
                fig.data[-1].line.shape = "hv"
            for name, color in [("Breakout", GREEN), ("Breakdown", RED)]:
                fig.add_trace(go.Scatter(x=x, y=frame[name], mode="markers", name=name,
                                         marker=dict(color=color, size=8, symbol="diamond")), row=1, col=1)
        else:
            line(key, frame[key], COLORS[OVERLAYS.index(key)], 1)
    for i, panel in enumerate(panels, 2):
        if panel == "Benchmark":
            aligned = comparison.reindex(frame.index).dropna(subset=["Stock", "Nifty 50"])
            if len(aligned) >= 2:
                for name, color in [("Stock", GREEN), ("Nifty 50", PURPLE)]:
                    line(name, 100 * (aligned[name] / aligned[name].iloc[0] - 1), color, i,
                         aligned.index.tz_localize(None))
        else:
            for j, name in enumerate(PANELS[panel]):
                if name in ("Volume", "Histogram"):
                    shades = colors if name == "Volume" else [GREEN if v >= 0 else RED for v in frame[name]]
                    fig.add_trace(go.Bar(x=x, y=frame[name], name=name, marker_color=shades, opacity=.75), row=i, col=1)
                else:
                    line(name, frame[name], COLORS[j], i)
        if panel in ("RSI", "Stochastic"):
            fig.update_yaxes(range=[0, 100], row=i, col=1)
            for level in ((30, 70) if panel == "RSI" else (20, 80)):
                fig.add_hline(y=level, line_dash="dot", line_color="#616987", row=i, col=1)
        fig.update_yaxes(title_text={"Benchmark": "Return %", "Volatility": "Vol %", "Drawdown": "DD %",
                                     "Volume": "Shares"}.get(panel, panel), row=i, col=1)
    fig.update_layout(height=400 + 165 * len(panels), hovermode="x unified", dragmode="zoom",
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      margin=dict(l=12, r=18, t=45, b=34), font=dict(size=11, color="#bbcde4"),
                      legend=dict(orientation="h", y=1.01, yanchor="bottom"), hoverlabel_bgcolor="#16213a")
    fig.update_xaxes(rangeslider_visible=False, showgrid=False, automargin=True, hoverformat="%d %b %Y")
    fig.update_yaxes(gridcolor="#213048", zerolinecolor="#43516b", side="right", automargin=True)
    fig.update_yaxes(title_text="₹", row=1, col=1)
    return fig


def activity(last, data, df):
    st.subheader("Market activity")
    st.write(movement(last))
    pressure = last["Pressure"]
    observations = market_observations(last)
    if "distance_200_pct" in observations:
        st.write(f"Close ₹{show(last.Close)} · {observations['distance_200_pct']:+.2f}% relative to SMA 200 "
                 f"(₹{show(last['SMA 200'])}).")
    if "momentum" in observations:
        st.write(f"RSI {show(last.RSI)} · {observations['momentum'].capitalize()} momentum over 14 sessions.")
    label = observations.get("pressure")
    label = f"{label} pressure estimate" if label else "Insufficient data"
    st.write(f"{label} · 20-session volume-weighted close location {show(pressure)} on a −1 to +1 scale. "
             "Every trade has a buyer and seller. This price and volume proxy cannot identify them or determine actual order flow.")
    fields = ["Volume", "Average volume", "Relative volume", "Volume trend %", "Value proxy"]
    values = [show(last[k], "×" if k == "Relative volume" else "%" if "%" in k else "") for k in fields]
    st.dataframe(pd.DataFrame([values], columns=["Shares", "Prior 20 average", "Relative", "5 vs 5 trend", "Close × shares (₹)"]),
                 hide_index=True, width="stretch")
    st.caption("Close × shares is a liquidity proxy. Trade identities, order book, actual classified volume and delivery data are unavailable.")
    vwap = intraday_vwap(data.intraday)
    if not vwap.empty and vwap.index[-1].date() == last.name.date() and pd.notna(vwap.iloc[-1]):
        st.write(f"Session VWAP estimate · ₹{show(vwap.iloc[-1])} through the {vwap.index[-1]:%d %b %Y %H:%M} IST five-minute bar.")
    else:
        st.caption("VWAP unavailable without suitable five-minute bars from the session open.")
    if len(df) > 1 and pd.notna(last["Volatility %"]) and pd.notna(df["Volatility %"].iloc[-2]):
        st.write(f"Annualised volatility moved from {show(df['Volatility %'].iloc[-2], '%')} "
                 f"on {df.index[-2]:%d %b} to {show(last['Volatility %'], '%')} on {last.name:%d %b %Y}.")


@st.fragment
def render(data):
    df = computed(data.symbol, data.daily)
    if df.empty:
        st.info("No verified daily history for this listing.")
        return
    st.html(summary(df))
    last = df.iloc[-1]
    index, issue = provider.benchmark()
    comparison = compare(df, index)
    if issue:
        st.caption(issue)
    if not index.empty:
        st.caption(f"Nifty 50 · Yahoo Finance, ^NSEI · Last index bar {index.index[-1]:%d %b %Y} IST · 15-minute cache")
    beta = comparison.Beta.get(last.name) if not comparison.empty else None
    st.caption(f"Beta vs Nifty 50 · {show(beta)} (252 matched returns)   |   Maximum drawdown · "
               f"{show(last['Maximum drawdown %'], '%')} since {df.index[0]:%d %b %Y}   |   "
               f"Distance from 52-week high {show(last['From high %'], '%')} and low {show(last['From low %'], '%')}")
    charts, readings, events, market = st.tabs(["Interactive chart", "Signal summary", "Levels & crosses", "Market activity"],
                                              key=f"tech_tabs_{data.symbol}", on_change="rerun")
    if charts.open:
        with charts:
            periods = [p for p in ranges(data) if p != "1D"] or ["Max"]
            with st.container(horizontal=True, vertical_alignment="center"):
                period = st.segmented_control("Range", periods, required=True, default="1Y" if "1Y" in periods else periods[-1],
                                              key=f"tech_range_{data.symbol}", label_visibility="collapsed")
                style = st.segmented_control("Display", ["Candles", "Line"], required=True, default="Candles",
                                             label_visibility="collapsed", key="tech_style")
            frame = df.loc[ranges(data)[period].index] if period != "Max" else df
            matched = comparison.reindex(frame.index).dropna(subset=["Stock", "Nifty 50"]) if not comparison.empty else comparison
            options = [v for v in PANELS if v != "Benchmark" or len(matched) >= 2]
            if len(matched) < 2:
                st.caption("Benchmark comparison needs two common adjusted closes in this range.")
            with st.container(horizontal=True):
                overlays = st.multiselect("Price overlays", OVERLAYS, ["SMA 50", "SMA 200"], key="overlays4")
                panels = st.multiselect("Indicator panels", options, ["Volume", "RSI", "MACD"], key=f"panels_{data.symbol}")
            if frame[["Open", "High", "Low"]].isna().any().any() and style == "Candles":
                st.caption("Incomplete OHLC data. Showing the close line.")
                style = "Line"
            st.plotly_chart(chart(frame, style, overlays, panels, comparison), theme=None,
                            config={"displaylogo": False}, key=f"technical_{data.symbol}_{period}")
            st.caption("Daily INR bars · Drag to zoom, double-click to reset. Price overlays use split-adjusted closes. "
                       "Returns use Yahoo adjusted closes against the Nifty 50 price index. Levels are historical estimates.")
            with st.expander("Daily values and comparison history"):
                history = frame.copy()
                if not comparison.empty:
                    history["Beta"] = comparison.Beta
                    history["Nifty 50"] = comparison["Nifty 50"]
                st.dataframe(history.sort_index(ascending=False), width="stretch")
    if readings.open:
        with readings:
            rows = [(n, show(x), status, period, rule) for n, x, status, period, rule in signals(last)]
            st.dataframe(pd.DataFrame(rows, columns=["Indicator", "Value", "Classification", "Sessions", "Rule"]),
                         hide_index=True, height="content", width="stretch")
            st.caption(f"{last.name:%d %b %Y} · Trend uses only the close and 50/200 alignment. The displayed trend value is SMA 200. "
                       "Classifications describe history and provide no investment recommendation.")
            st.write(" · ".join(f"{k} {show(last[k])}" for k in ["ATR", "Upper band", "Lower band", "Signal", "Histogram", "OBV"]))
    if events.open:
        with events:
            st.caption("Estimated levels use unique swing highs and lows confirmed two sessions later. They can fail.")
            for name in ("Support", "Resistance"):
                st.write(f"{name} · {show(last[name])} INR · Distance {show(last[name+' distance %'], '%')}")
            record = df[["Swing High", "Swing Low", "Breakout", "Breakdown"]].copy()
            for cross in ("Golden cross", "Death cross"):
                record[cross] = df.Close.where(df[cross].eq(True))
            st.dataframe(record.dropna(how="all").sort_index(ascending=False), width="stretch")
            st.caption("Dates are confirmation dates. Crosses show the closing price. Breaks show the prior level.")
    if market.open:
        with market:
            activity(last, data, df)
            st.markdown("#### Recent activity · 60 sessions")
            recent = df.tail(60)
            fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=.08)
            for i, (key, title) in enumerate([("Relative volume", "Volume / prior mean"), ("Pressure", "Pressure")], 1):
                fig.add_trace(go.Bar(x=recent.index.tz_localize(None), y=recent[key], name=title,
                                     marker_color=PURPLE if i == 1 else GREEN), row=i, col=1)
            fig.add_hline(y=2, line_dash="dot", line_color=RED, row=1, col=1)
            fig.update_yaxes(range=[-1, 1], row=2, col=1)
            fig.update_layout(height=360, hovermode="x unified", margin=dict(t=15, b=10))
            st.plotly_chart(fig, key="activity_history")
            st.caption("Dotted line marks unusual volume. Pressure measures where closes fall within daily ranges, weighted by volume.")
            st.dataframe(recent[["Price change %", "Volume change %", "Relative volume", "Pressure", "Value proxy"]].iloc[::-1],
                         width="stretch", height=230)
