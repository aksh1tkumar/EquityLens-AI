"""Plotly price and volume views over a single cached exchange listing."""

import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

from equitylens.data.market import price_return, ranges

UP, DOWN = "#25e7a4", "#ff697e"


def figure(frame, period, style):
    """Use naive IST wall times so a browser in another timezone cannot shift dates."""
    dates = frame.index.tz_localize(None)
    intraday = period == "1D"
    fmt = "%d %b %Y, %H:%M" if intraday else "%d %b %Y"
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[0.78, 0.22], vertical_spacing=0.04)
    price = frame.Close
    colour = UP if price.iloc[-1] >= price.iloc[0] else DOWN
    if style == "Candles":
        trace = go.Candlestick(
            x=dates, open=frame.Open, high=frame.High, low=frame.Low, close=price,
            increasing_line_color=UP, decreasing_line_color=DOWN, name="OHLC · INR",
            hovertemplate="Open ₹%{open:,.2f} · High ₹%{high:,.2f}<br>Low ₹%{low:,.2f} · Close ₹%{close:,.2f}<extra></extra>",
        )
    else:
        trace = go.Scatter(
            x=dates, y=price, mode="lines", line=dict(color=colour, width=2),
            fill="tozeroy", fillcolor="rgba(37,231,164,0.10)" if colour == UP else "rgba(255,105,126,0.10)",
            name="Price", hovertemplate="₹%{y:,.2f}<extra></extra>",
        )
    fig.add_trace(trace, row=1, col=1)
    volume = frame.Volume
    if volume.notna().any():
        colours = [UP if end >= start else DOWN for start, end in zip(frame.Open.fillna(price), price)]
        fig.add_trace(go.Bar(x=dates, y=volume, marker_color=colours, opacity=0.62, name="Volume",
                             hovertemplate="%{y:,.0f} shares<extra></extra>"), row=2, col=1)
    else:
        fig.add_annotation(text="Volume unavailable", x=.5, y=.08, xref="paper", yref="paper", showarrow=False)
    fig.update_layout(
        height=286, margin=dict(l=8, r=58, t=12, b=30), showlegend=False,
        hovermode="x unified", hoversubplots="axis", dragmode="zoom",
        font=dict(color="#abbdd5", size=11), hoverlabel=dict(bgcolor="#17233b", font_color="white"),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
    )
    fig.update_xaxes(rangeslider_visible=False, showgrid=False, hoverformat=fmt, automargin=True,
                     tickformat="%H:%M" if intraday else None, nticks=5)
    fig.update_yaxes(side="right", gridcolor="#1e2d40", zeroline=False, fixedrange=False, automargin=True)
    fig.update_yaxes(tickprefix="₹", row=1, col=1)
    fig.update_yaxes(nticks=2, tickformat=".2s", row=2, col=1)
    if style == "Line":
        pad = max((price.max() - price.min()) * .10, price.max() * .002)
        fig.update_yaxes(range=[max(0, price.min() - pad), price.max() + pad], row=1, col=1)
    return fig


@st.fragment
def render_chart(data):
    periods = ranges(data)
    if not periods:
        st.info("No verified price history is available for this listing.")
        return
    symbol = data.symbol
    default = "1Y" if "1Y" in periods else list(periods)[-1]
    period = st.segmented_control(
        "History range", list(periods), default=default, required=True, key=f"period_{symbol}",
        label_visibility="collapsed", width="stretch", wrap=True,
    )
    frame = periods.get(period, periods[default])
    candles = frame[["Open", "Low", "High"]].notna().all().all()
    change = price_return(frame)
    with st.container(horizontal=True, vertical_alignment="center", horizontal_alignment="distribute"):
        style = st.segmented_control(
            "Chart type", ["Line", "Candles"] if candles else ["Line"], default="Line",
            required=True, label_visibility="collapsed", key=f"style_{symbol}_{candles}",
        )
        tone = "up" if change > 0 else "down" if change < 0 else ""
        st.html(f'<b class="{tone}">{period} {change:+.2f}%</b>', width="content")
    fig = figure(frame, period, style)
    if period != "1D":
        with st.expander("Moving averages and Nifty 50", on_change="rerun") as controls:
            if controls.open:
                overlays = st.multiselect("Simple moving averages", [20, 50, 100, 200],
                                          format_func=lambda n: f"SMA {n}", key="sma_" + symbol)
                for n in overlays:
                    line = data.daily.Close.rolling(n).mean().reindex(frame.index)
                    if line.notna().any():
                        fig.add_trace(go.Scatter(x=line.index.tz_localize(None), y=line, name=f"SMA {n}",
                                                mode="lines", connectgaps=False), row=1, col=1)
                        fig.update_yaxes(autorange=True, row=1, col=1)
                    else:
                        st.caption(f"SMA {n} requires more history.")
                if st.toggle("Compare adjusted returns", key="compare_" + symbol):
                    from equitylens.analytics.technical import compare
                    from equitylens.data.provider import benchmark
                    index, issue = benchmark()
                    paired = compare(frame, index)
                    if not paired.empty:
                        paired = paired[["Stock", "Nifty 50"]].dropna()
                    if len(paired) > 1:
                        growth = (paired / paired.iloc[0] - 1)*100
                        st.line_chart(growth, y_label="Return (%)", color=["#39e7ac", "#ac9aff"])
                        st.caption("Common dates · Adjusted stock vs Nifty 50 price index, Yahoo Finance.")
                    else:
                        st.info(issue or "Insufficient common adjusted prices.")
    st.plotly_chart(fig, key=f"plot_{symbol}_{period}_{style}",
                    theme=None, config={"displaylogo": False, "displayModeBar": "hover",
                                        "modeBarButtonsToRemove": ["select2d", "lasso2d", "toImage"]})
    fmt = "%d %b %Y %H:%M" if period == "1D" else "%d %b %Y"
    step = "5 min IST" if period == "1D" else "Daily"
    st.caption(f"{frame.index[0]:{fmt}} – {frame.index[-1]:{fmt}} · {step} · INR and shares")
    st.caption("Close-to-close price return, excluding dividends. Drag to zoom. Double-click to reset.")
