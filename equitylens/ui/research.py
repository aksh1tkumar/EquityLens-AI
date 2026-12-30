"""Shared presentation for analysis pages."""

from html import escape

import pandas as pd
import plotly.express as px
import streamlit as st

from equitylens.ui.formatting import indian

COLORS = ["#39e7ac", "#ac9aff", "#63b4ff", "#fdbb64", "#f77791"]


def value(x, suffix="", digits=2):
    return "—" if x is None or pd.isna(x) else indian(x, digits) + suffix


def cards(title, metrics, note=""):
    items = "".join(f"<div><small>{escape(k)}</small><strong>{escape(str(v))}</strong></div>"
                    for k, v in metrics.items())
    st.html(f'<section class="panel pulse"><h3>{escape(title)}</h3><div class="pulse-grid">{items}</div>'
            f'<small>{escape(note)}</small></section>')


def plot(fig, title, key, height=315):
    fig.update_layout(template="plotly_dark", title=dict(text=title, font_size=15), height=height,
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", colorway=COLORS,
                      margin=dict(l=12, r=16, t=54, b=12), legend=dict(orientation="h", y=-.25),
                      font=dict(color="#c5d5ea", size=12), hovermode="closest")
    fig.update_yaxes(gridcolor="#20324a")
    st.plotly_chart(fig, key=key, theme=None, config={"displaylogo": False})


def bars(frame, x, cols, title, key):
    if not frame.empty and frame[cols].notna().any().any():
        plot(px.bar(frame, x=x, y=cols, barmode="group", color_discrete_sequence=COLORS,
                    labels={"value": "", "variable": ""}), title, key)
    else:
        st.caption(title + " · Insufficient data")
