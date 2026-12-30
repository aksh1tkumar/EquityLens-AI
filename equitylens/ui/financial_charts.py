"""Chart definitions shared by the statement pages and the overview selector."""

import plotly.graph_objects as go

from equitylens.analytics.statements import LABELS, previous
from equitylens.ui.formatting import indian

# Series use the same canonical keys as the statements and ratio tables.
CHARTS = {
    "Revenue vs net profit": ("bar", "amount", "revenue", "profit"),
    "Revenue and EBITDA growth": ("bar", "%", "growth:revenue", "growth:ebitda"),
    "Net profit margin": ("line", "%", "Net profit margin"),
    "ROE vs ROCE": ("line", "%", "ROE", "ROCE"),
    "Debt vs shareholders’ equity": ("bar", "amount", "debt", "equity"),
    "Operating cash flow vs net profit": ("bar", "amount", "cfo", "profit"),
    "Free cash flow": ("bar", "amount", "fcf"),
    "Historical EPS": ("line", "per share", "eps", "diluted"),
    "Asset and liability composition": ("bar", "amount", "ca", "nca", "cl", "ncl"),
    "Net working capital": ("bar", "amount", "Working capital"),
    "Profitability ratios": ("line", "%", "Gross margin", "EBITDA margin", "Operating margin", "Net profit margin"),
    "Interest coverage": ("line", "×", "Interest coverage"),
}
FINANCIAL = {
    "Earnings and interest income": ("bar", "amount", "profit", "nii"),
    "ROE vs ROA": ("line", "%", "ROE", "ROA"),
    "Historical EPS": CHARTS["Historical EPS"],
    "Shareholders’ equity": ("bar", "amount", "equity"),
    "Net profit": ("bar", "amount", "profit"),
}
COLORS = ("#3de1b5", "#ac97ff", "#5eabff", "#ffc569")


def figure(book, dates, ratios, growth, title):
    kind, unit, *keys = (CHARTS if book.industrial else FINANCIAL)[title]
    mode = "YoY" if book.annual else "Quarterly YoY"
    scale = book.scale if unit == "amount" else 1
    axis = {"amount": book.unit, "per share": book.source.currency + " / share"}.get(unit, unit)
    fig = go.Figure()
    calendar = [dates[-1]]
    while calendar[-1] > dates[0] and len(calendar) < 120:
        calendar.append(previous(calendar[-1], 12 if book.annual else 3))
    dates = sorted(set(dates).union(d for d in calendar if d >= dates[0]))
    labels = [d.strftime("%b %Y") for d in dates]
    for color, key in zip(COLORS, keys):
        values = []
        field = key.removeprefix("growth:")
        for d in dates:
            if key.startswith("growth:"):
                value = growth.get(d, {}).get(mode, {}).get(field)
            elif key in LABELS:
                value = book.rows.get(d, {}).get(key)
            else:
                entry = ratios.get(d, {}).get(key)
                value = entry.value if entry else None
            values.append(value / scale if isinstance(value, (int, float)) else None)
        if all(v is None for v in values):
            continue
        name = LABELS.get(field, field).replace(" · common shareholders", "")
        if key.startswith("growth:"):
            name += " YoY"
        kwargs = dict(x=labels, y=values, name=name, marker_color=color,
                      customdata=[indian(v) if v is not None else "N/A" for v in values],
                      hovertemplate=name + " · %{customdata} " + axis + "<extra></extra>")
        if kind == "bar":
            fig.add_bar(**kwargs)
        else:
            fig.add_scatter(**kwargs, mode="lines+markers", line=dict(width=2.5, color=color),
                            marker_size=7, connectgaps=False)
    fig.update_layout(height=325, barmode="group", bargap=.3, hovermode="x unified",
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      hoverlabel=dict(bgcolor="#14213a", font_color="white"),
                      legend=dict(orientation="h", x=0, y=1.04, yanchor="bottom"),
                      font=dict(color="#bdcbe1", size=12), margin=dict(l=72, r=12, t=48, b=45))
    fig.update_xaxes(type="category", showgrid=False, automargin=True)
    fig.update_yaxes(title=axis, gridcolor="#1c2b40", zerolinecolor="#7083a0",
                     rangemode="tozero", automargin=True, tickformat=",~g")
    return fig
