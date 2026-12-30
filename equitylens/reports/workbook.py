"""Five private presentation sheets built from one validated evidence snapshot."""

from collections import defaultdict
from io import BytesIO
from textwrap import shorten

import pandas as pd
from openpyxl import Workbook
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter as col
from openpyxl.worksheet.datavalidation import DataValidation

from equitylens.analytics.growth import change
from equitylens.analytics.peers import metrics as peer_metrics
from equitylens.analytics.statements import previous
from equitylens.data.market import number, ranges
from equitylens.reports.common import price_stamp, series
from equitylens.reports.package import finish
from equitylens.reports.premium import LABELS, bars, heat, safe
from equitylens.reports.visuals import (
    AMT,
    BLUE,
    COLORS,
    DELTA,
    GREEN,
    GREY,
    MONEY,
    MULT,
    NAVY,
    PALE,
    PCT,
    RED,
    START,
    WHITE,
    base,
    box,
    card,
    panel,
    plot,
    select,
)

SHEETS = [
    "Company Overview",
    "Financial Performance",
    "Market Analysis",
    "Valuation & Peers",
    "Risk & Insights",
]
NA = "—"
BLOCKS = [(2, 13), (16, 12), (29, 12)]


def scaled(v, divisor=100):
    n = number(v)
    return n / divisor if n is not None else None


def value(c, v, fmt=AMT):
    c.value = NA if number(v) is None else float(v)
    c.number_format = fmt
    return c


def label(ws, row, j, width, text):
    return box(ws, row, j, width, text, 10, GREY)


def stat(ws, row, j, w, name, v, fmt=AMT):
    label(ws, row, j, w // 2, name)
    return value(box(ws, row, j + w // 2, w - w // 2, "", 11, BLUE, bold=True, align="right"), v, fmt)


def sample(frame, n):
    return frame.iloc[[round(i * (len(frame) - 1) / (n - 1)) for i in range(n)]]


def data(ws, row, headers, rows, start=42):
    """Only compact plotted observations go into hidden columns."""
    for i, fields in enumerate([headers, *rows], row):
        for j, x in enumerate(fields, start):
            if isinstance(x, str):
                cell = ws.cell(i, j, x)
                cell.data_type = "s"
            elif number(x) is not None:
                ws.cell(i, j, float(x))


class Dashboard:
    def __init__(self, r):
        self.r = r
        self.book = Workbook()
        self.book.remove(self.book.active)
        self.book.properties.creator = "Akshit Kumar"
        self.sheets = [self.book.create_sheet(name) for name in SHEETS]
        self.o, self.f, self.m, self.v, self.risk = self.sheets
        self.cache = defaultdict(dict)
        self.sparks = defaultdict(list)
        self.price = number(r["quote"].get("price"), positive=True)
        self.b = r["book"]
        self.dates = list(self.b.dates)[-5:]
        self.bank = not self.b.industrial
        self.unit = r["unit"]
        self.health = r["health"]
        self.own = r["ownership"]
        self.series = {}
        for group in ("Income", "Balance", "Cash", "Ratios"):
            for key, _, unit, vals, _ in series(r, group):
                self.series[key] = [scaled(x, 100 if unit == "%" else 1) for x in vals[-5:]]
        for idx, ws in enumerate(self.sheets):
            base(ws, r, self.sheets, idx)
            box(ws, 2, 29, 12, f"Market   /   {price_stamp(r)}", 11, BLUE, WHITE, True, "right")
            box(ws, 43, 2, 39, f"{r['references'][0]}     •     {r['references'][1]}", 9, GREY, "F3F7FC")
            box(
                ws,
                44,
                2,
                39,
                f"Private   /   {r['generated']:%d %b %Y %H:%M IST}    •    {r['reconciliation'][0]}    •    {len(r['reconciliation']) - 1} source differences   /   Review filings in app    •    —  Unavailable or inapplicable",
                9,
                GREY,
                "F3F7FC",
            )

    def formula(self, c, expr, v, fmt="General"):
        c.value = "=" + expr
        c.number_format = fmt
        self.cache[self.sheets.index(c.parent) + 1][c.coordinate] = NA if v is None else v
        return c

    def kpi(self, ws, k, title, v, fmt, note="", expr=None):
        j = START[k]
        card(ws, j, title, ("chart", "bank", "bars", "ledger", "pie")[k])
        c = box(ws, 8, j + 1, 6, "", 18, NAVY, bold=True)
        if expr:
            self.formula(c, expr, v, fmt)
        else:
            value(c, v, fmt)
        label(ws, 10, j, 7, note)
        return c

    def spark(self, ws, j, source, c, start, end):
        if end > start:
            box(ws, 9, j + 4, 3)
            self.sparks[self.sheets.index(ws) + 1].append(
                (col(j + 4) + "9", f"'{source.title}'!{col(c)}{start}:{col(c)}{end}")
            )

    def annual(self):
        f = self.f
        bank = self.bank
        dates = self.dates
        unit = self.unit
        select(f, 13, "Fiscal end   /   KPI cards", ["FY " + str(d.date()) for d in dates], "ReportYear")
        keys = (
            [
                "nii" if "nii" in self.series else "revenue",
                "profit",
                "eps",
                "deposits" if "deposits" in self.series else "assets",
                "loans" if "loans" in self.series else "equity",
            ]
            if bank
            else ["revenue", "ebitda", "pat", "eps", "fcf"]
        )
        charts = [
            ("Earnings   /   " + unit, [keys[0], "profit"] if bank else ["revenue", "profit"], "col"),
            (
                "Balance mix   /   " + unit if bank else "Profit margins",
                keys[3:] if bank else ["EBITDA margin", "Net profit margin"],
                "col" if bank else "line",
            ),
            ("Returns on capital", ["ROE", "ROA" if bank else "ROCE"], "line"),
            (
                "Earnings per share   /   " + str(self.b.source.currency)
                if bank
                else "Cash conversion   /   " + unit,
                ["eps"] if bank else ["cfo", "profit"],
                "col",
            ),
            ("Capital   /   " + unit, ["equity", "profit"] if bank else ["debt", "equity"], "col"),
        ]
        order = list(dict.fromkeys(keys + ["profit", "ROE"] + [x for _, cols, _ in charts for x in cols]))
        pos = {x: 44 + i for i, x in enumerate(order)}

        def values(k):
            return self.series.get(k, [None] * len(dates))

        data(
            f,
            1,
            ["End", "Year"] + [LABELS.get(x, x.title()) for x in order],
            [
                ["FY " + str(d.date()), d.strftime("%b %y")] + [values(x)[i] for x in order]
                for i, d in enumerate(dates)
            ],
        )
        n = len(dates) + 1
        for ws, items in [(f, keys), (self.o, [keys[0], "profit", "ROE"])]:
            for k, key in enumerate(items, 0 if ws == f else 2):
                title = LABELS.get(key, key if key.isupper() else key.title())
                unit_label = self.b.source.currency if key == "eps" else unit
                title += ("  ·  " + str(unit_label)) if key != "ROE" else ""
                vals = values(key)
                x = col(pos[key])
                y = col(65 + order.index(key))
                for i, d in enumerate(dates):
                    prior = previous(d, 12)
                    if prior in dates and vals[i] is not None:
                        old = vals[dates.index(prior)]
                        growth = scaled(change(old, vals[i], key))
                        if growth is not None:
                            f[y + str(i + 2)] = growth

                def lookup(letter):
                    src = "'Financial Performance'!"
                    return safe(f"INDEX({src}{letter}2:{letter}{n},MATCH(ReportYear,{src}AP2:AP{n},0))")

                self.kpi(
                    ws,
                    k,
                    title,
                    vals[-1] if vals else None,
                    PCT if key == "ROE" else AMT,
                    "YoY   /   full history trend",
                    lookup(x) if dates else None,
                )
                j = START[k]
                if dates:
                    c = box(ws, 9, j, 4, "", 10, GREY, bold=True)
                    self.formula(c, lookup(y), f[y + str(n)].value, DELTA)
                    for op, color in [("greaterThan", GREEN), ("lessThan", RED)]:
                        ws.conditional_formatting.add(
                            c.coordinate, CellIsRule(operator=op, formula=["0"], font=Font(color=color))
                        )
                    if sum(v is not None for v in vals) > 1:
                        self.spark(ws, j, f, pos[key], 2, n)
        if dates:
            self.formula(self.o["R10"], "ReportYear", "FY " + self.r["fy"])
        for ws, i, j, w, index in [
            (self.o, 25, 2, 13, 0),
            (f, 12, 10, 15, 0),
            (f, 12, 26, 15, 1),
            (f, 25, 2, 13, 2),
            (f, 25, 16, 12, 3),
            (f, 25, 29, 12, 4),
        ]:
            title, metrics, kind = charts[index]
            panel(ws, i, j, w, 12, title)
            cols = [pos[x] for x in metrics if any(v is not None for v in values(x))]
            plot(ws, f, (i + 1, j, w, 11), 2, n, cols, kind, "0%" if kind == "line" else "#,##0", 43, True)
        box(f, 15, 2, 7, "Efficiency   /   latest", 11, NAVY, bold=True)
        for i, key in enumerate(
            ["ROE", "ROA", "Capital adequacy"]
            if bank
            else ["ROE", "Operating margin", "Net profit margin", "ROCE"],
            0,
        ):
            label(f, 16 + 2 * i, 2, 7, key)
            c = value(
                box(f, 17 + 2 * i, 2, 7, "", 10, BLUE, bold=True, align="right"),
                scaled(self.r["annual"].get(key)),
                PCT,
            )
            bars(f, c.coordinate, 1)
        box(f, 38, 2, 7, "Annual growth", 11, NAVY, bold=True)
        for i, key in enumerate(keys[:3], 39):
            label(f, i, 2, 7, LABELS.get(key, key if key.isupper() else key.title()))
            for j, d in enumerate(dates):
                if i == 39:
                    box(f, 38, 9 + j * 3, 3, d.strftime("%b %y"), 9, BLUE, bold=True, align="center")
                value(
                    box(f, i, 9 + j * 3, 3, "", 10, align="center"),
                    f.cell(j + 2, 65 + order.index(key)).value,
                    PCT,
                )
        heat(f, "I39:W41", True)
        box(f, 38, 26, 15, "Latest year   /   interpretation", 11, NAVY, bold=True)
        for i, key in enumerate([keys[0], "profit", "eps"], 39):
            delta = f.cell(n, 65 + order.index(key)).value
            text = (
                "No positive comparable base"
                if delta is None
                else f"{'rose' if delta > 0 else 'fell' if delta < 0 else 'unchanged'} {abs(delta):.1%} year on year"
            )
            label(f, i, 26, 15, f"{LABELS.get(key, key if key.isupper() else key.title())}   /   {text}")

    def market(self):
        m, o, r = self.m, self.o, self.r
        daily = r["data"].daily
        ind = r["indicators"]
        windows = {
            k: v for k, v in ranges(r["data"]).items() if k in ("1M", "3M", "6M", "1Y", "3Y", "5Y", "Max")
        }
        beta = r["benchmark"]
        vol = daily.get("Volume")
        avg = vol.tail(20).mean() if vol is not None and vol.tail(20).count() == 20 else None
        for ws in (o, m):
            self.kpi(ws, 0, "Latest price", self.price, MONEY, "Daily close change")
            delta = scaled(r["market"].get("Price change %"))
            value(
                box(ws, 9, 2, 4, "", 10, GREEN if delta is not None and delta >= 0 else RED, bold=True),
                delta,
                DELTA,
            )
        self.kpi(o, 1, "Market cap   ·   ₹ crore", scaled(r["market_cap"], 1e7), AMT, "Provider snapshot")
        self.kpi(m, 1, "One-year return", scaled(r["returns"].get("1Y")), PCT, "Close to close")
        self.kpi(m, 2, "Volatility", scaled(ind.get("Volatility %")), PCT, "20 sessions   /   annualised")
        self.kpi(
            m,
            3,
            "Beta",
            beta.Beta.get(r["market"].get("date")) if len(beta) else None,
            AMT,
            "252 returns   /   Nifty 50",
        )
        self.kpi(m, 4, "Average volume", avg, "#,##0", "Shares   /   20 sessions")
        choice = select(m, 13, "Price & volume", windows, "PriceWindow", "1Y" if "1Y" in windows else None)
        panel(m, 12, 10, 15, 12, "Sampled close   /   ₹")
        panel(m, 12, 26, 15, 12, "Adjusted return   /   common dates")
        panel(o, 12, 2, 23, 12, "Price history   /   ₹   •   period set in Market Analysis")
        panel(m, 25, 2, 13, 12, "Trading volume   /   million shares")
        if windows:
            count = min(30, min(map(len, windows.values())))
            volume = all("Volume" in v and v.Volume.count() == len(v) for v in windows.values())
            for k, (name, frame) in enumerate(windows.items()):
                rows = [
                    [d.strftime("%d %b %y"), x.Close, scaled(x.get("Volume"), 1e6)]
                    for d, x in sample(frame, count).iterrows()
                ]
                data(
                    m,
                    1,
                    [name, "Price", "Volume"][: 2 + volume],
                    [row[: 2 + volume] for row in rows],
                    46 + k * 3,
                )
            data(m, 1, ["Date", "Price", "Volume"], [])
            for i in range(2, count + 2):
                for offset in range(2 + volume):
                    refs = [col(46 + 3 * k + offset) + str(i) for k in range(len(windows))]
                    idx = 'MATCH(PriceWindow,{"' + '","'.join(windows) + '"},0)'
                    self.formula(
                        m.cell(i, 42 + offset),
                        f'IFERROR(CHOOSE({idx},{",".join(refs)}),"")',
                        m[refs[list(windows).index(choice.value)]].value,
                    )
            for ws, j, w in [(m, 10, 15), (o, 2, 23)]:
                plot(ws, m, (13, j, w, 11), 2, count + 1, [43], "area", category=42)
                self.spark(ws, 2, m, 43, 2, count + 1)
            plot(m, m, (26, 2, 13, 11), 2, count + 1, [44] if volume else [], "col", "0.0", 42)
            for i, k in enumerate(windows, 16):
                stat(m, i, 2, 7, k, scaled(r["returns"].get(k)), PCT)
            label(m, 15, 2, 7, "Price returns")
        else:
            for ws, row, j, w in [(o, 14, 2, 23), (m, 14, 10, 15), (m, 27, 2, 13)]:
                label(ws, row, j, w, "Insufficient daily history")
        paired = False
        if len(beta) > 1:
            pair = beta[["Stock", "Nifty 50"]].dropna().tail(253)
            if len(pair) > 1 and (pair.iloc[0] > 0).all():
                paired = True
                frame = sample(pair / pair.iloc[0] - 1, min(30, len(pair)))
                data(
                    m,
                    1,
                    ["Date", "Stock", "Nifty 50"],
                    [[d.strftime("%b %y"), *x] for d, x in frame.iterrows()],
                    72,
                )
                plot(m, m, (13, 26, 15, 10), 2, len(frame) + 1, [73, 74], "line", "0%", 72)
                label(
                    m,
                    23,
                    26,
                    15,
                    f"{pair.index[0]:%d %b %y} – {pair.index[-1]:%d %b %y}   /   dividend treatment may differ",
                )
        if not paired:
            label(m, 14, 26, 15, "Paired history unavailable")
        panel(m, 25, 16, 12, 12, "Technical indicators")
        for i, key in enumerate(("RSI", "MACD", "SMA 50", "SMA 200", "Relative volume"), 26):
            stat(
                m,
                i * 2 - 25,
                16,
                12,
                key,
                ind.get(key),
                AMT if key == "RSI" else MULT if key == "Relative volume" else MONEY,
            )
        panel(m, 25, 29, 12, 12, "52-week range   /   ₹")
        low = high = position = None
        if (
            len(daily) > 1
            and (daily.index[-1] - daily.index[0]).days >= 364
            and {"High", "Low"} <= set(daily)
        ):
            period = daily.loc[daily.index > daily.index[-1] - pd.Timedelta(weeks=52)]
            if period[["High", "Low"]].notna().all().all():
                low, high = period.Low.min(), period.High.max()
                close = number(period.Close.iloc[-1])
                if close and low <= close <= high and high > low:
                    position = (close - low) / (high - low)
        stat(m, 27, 29, 12, "Low", low, MONEY)
        stat(m, 28, 29, 12, "High", high, MONEY)
        label(m, 30, 29, 12, "Last close within range")
        bars(
            m, value(box(m, 31, 29, 12, "", 11, BLUE, bold=True, align="right"), position, PCT).coordinate, 1
        )
        stat(m, 34, 29, 12, "Max drawdown", scaled(ind.get("Maximum drawdown %")), PCT)
        label(m, 35, 29, 12, "Full available adjusted history")
        for (j, w), title, note in zip(
            BLOCKS,
            ["Momentum", "Trend", "Reading the chart"],
            [
                "RSI signal   /   " + str(r["activity"].get("momentum", NA)),
                "Market screen   /   " + str(r["market"].get("trend", NA)),
                "Sampled daily bars can omit extremes.",
            ],
        ):
            box(m, 38, j, w, title, 11, NAVY, bold=True)
            box(m, 39, j, w, note, 10, GREY, height=2)

    def distribution(self, ws, row, j, w, items, title, source, first, palette=COLORS):
        panel(ws, row, j, w, 12, title)
        if not items and first == 1:
            label(ws, row + 2, j, w, "No complete dated ownership split")
            for i, key in enumerate(["ROE", "ROA", "P/B", "P/E"], row + 4):
                stat(
                    ws,
                    i,
                    j,
                    w,
                    key,
                    scaled(self.r["annual"].get(key), 100 if key.startswith("R") else 1),
                    PCT if key.startswith("R") else MULT,
                )
            label(ws, row + 9, j, w, "Fiscal context only   /   ownership unknown")
        elif items:
            data(ws, first, ["Group", "Weight"], items)
            plot(
                ws,
                ws,
                (row + 1, j, w // 2, 10),
                first + 1,
                first + len(items),
                [43],
                "ring",
                category=42,
                palette=palette,
            )
            for i, (name, v) in enumerate(items):
                box(
                    ws,
                    row + 3 + i * 2,
                    j + w // 2,
                    w - w // 2,
                    f"●  {name}   {v:.1%}" if first == 1 else f"●  {name}   {v}",
                    10,
                    palette[i],
                    bold=True,
                )
        else:
            label(ws, row + 3, j, w, "No complete distribution")
            label(
                ws,
                row + 5,
                j,
                w,
                "Verify dated issuer disclosures." if first == 1 else "Headline tone needs source coverage.",
            )
        label(ws, row + 11, j, w, source)

    def research(self):
        r, o, s, h = self.r, self.o, self.risk, self.health
        total = h["total"]
        panel(o, 12, 26, 15, 12, "Financial health   /   experimental")
        if total is None:
            box(
                o,
                14,
                26,
                7,
                "Industrial score excluded" if self.bank else "Score withheld",
                11,
                BLUE,
                bold=True,
                height=2,
            )
            box(
                o,
                16,
                26,
                7,
                "Review sector measures." if self.bank else "Check available history and coverage.",
                10,
                GREY,
                height=3,
            )
        else:
            data(o, 6, ["Group", "Points"], [["Score", total], ["Remaining", 100 - total], ["Spacer", 100]])
            plot(o, o, (13, 26, 7, 7), 7, 9, [43], "gauge", category=42, palette=(BLUE, PALE, WHITE))
        value(box(o, 20, 26, 7, "", 14, BLUE, bold=True, align="center"), total, '0.0" / 100"')
        box(o, 22, 26, 7, h["label"], 10, GREY, align="center")
        label(o, 23, 26, 15, f"Coverage   {h['coverage']:.0f}%    •    Each category carries 20 points")
        for i, (name, v) in enumerate(h["scores"].items()):
            label(o, 13 + i * 2, 33, 8, name)
            bars(o, value(box(o, 14 + i * 2, 33, 8, "", 10, BLUE, align="right"), v, "0.0").coordinate)
        owner = self.own.get("latest", {})
        source = (
            f"{self.own['source']}   /   {self.own['date']:%d %b %Y}" if self.own else "Ownership unavailable"
        )
        if source.lower().startswith("manual"):
            source = "Unverified session input   /   " + str(self.own["date"].date())
        items = [(k.title(), scaled(owner.get(k))) for k in ("promoter", "public", "other")]
        if any(v is None or v < 0 for _, v in items) or abs(sum(v for _, v in items) - 1) > 0.001:
            items = []
        for ws, row, j, w in [(o, 25, 16, 12), (s, 12, 2, 13)]:
            self.distribution(ws, row, j, w, items, "Shareholding mix", source, 1)
        for k, key in enumerate(("promoter", "fpi", "dii")):
            self.kpi(s, k, ["Promoter", "FII / FPI", "DII"][k], scaled(owner.get(key)), PCT, source)
        self.kpi(s, 3, "Financial health", total, '0.0" / 100"', h["label"])
        self.kpi(
            s, 4, "Max drawdown", scaled(r["indicators"].get("Maximum drawdown %")), PCT, "Adjusted history"
        )
        frame = r["holdings"].tail(8)
        panel(s, 12, 16, 12, 12, "Institutional ownership")
        cols = []
        if len(frame) > 1:
            data(
                s,
                7,
                ["Period", "FPI", "DII"],
                [[d.strftime("%b %y"), scaled(x.fpi), scaled(x.dii)] for d, x in frame.iterrows()],
            )
            cols = [j for j, k in enumerate(["fpi", "dii"], 43) if frame[k].count() > 1]
        if not len(frame):
            label(s, 14, 16, 12, "No dated institutional filings")
            box(s, 16, 16, 12, "Watchlist   /   risk evidence", 11, BLUE, bold=True)
            for i, x in enumerate(
                [x for x in r["risks"] if x["Level"] in ("High", "Moderate", "Low")][:5], 17
            ):
                label(s, i, 16, 12, x["Evidence"])
        elif cols:
            plot(s, s, (13, 16, 12, 10), 8, 7 + len(frame), cols, "line", "0.0%", 42)
        else:
            for i, k in enumerate(("mutual_funds", "insurance", "government", "retail", "pledged"), 14):
                stat(s, i, 16, 12, k.replace("_", " ").title(), scaled(owner.get(k)), PCT)
            label(s, 21, 16, 12, "Too few filings for a trend. Pledge uses promoter shares.")
        label(s, 23, 16, 12, "Subgroups can overlap. Do not add to public holdings.")
        tones = [(k, sum(x["tone"] == k for x in r["articles"])) for k in ("Positive", "Negative", "Neutral")]
        self.distribution(
            s,
            12,
            29,
            12,
            tones if sum(v for _, v in tones) else [],
            "Headline tone   /   counts",
            f"Keyword screen   •   {r['news_checked']:%d %b %Y}",
            20,
            (GREEN, RED, BLUE),
        )
        panel(s, 25, 2, 13, 12, "Risk screens   /   severity")
        levels = {"High": "FFD9DE", "Moderate": "FFE9BF", "Low": "D2F3E6"}
        risks = sorted(
            r["risks"], key=lambda x: list(levels).index(x["Level"]) if x["Level"] in levels else 3
        )
        for i, x in enumerate(risks[:10], 26):
            label(s, i, 2, 9, x["Category"])
            box(
                s,
                i,
                11,
                4,
                x["Level"] if x["Level"] in levels else NA,
                10,
                NAVY,
                levels.get(x["Level"], PALE),
                True,
                "center",
            )
        panel(s, 25, 16, 12, 12, "Health by category   /   20")
        for i, (key, v) in enumerate(h["scores"].items()):
            label(s, 26 + 2 * i, 16, 12, key)
            bars(s, value(box(s, 27 + 2 * i, 16, 12, "", 10, BLUE, align="right"), v, "0.0").coordinate)
        good = [
            x["Metric"] + " above benchmark" if x["Better"] == "Higher" else x["Metric"] + " below benchmark"
            for x in h["breakdown"]
            if x["Credit %"] == 100
        ]
        flags = [x["Level"] + "   /   " + x["Evidence"] for x in risks if x["Level"] in ("High", "Moderate")]
        flags += ["Weak vs benchmark   /   " + k for k in h["weaknesses"]]
        for ws in (o, s):
            for j, w, title, lines, color in [
                (2, 13, "Strengths", good, GREEN),
                (16, 12, "Risk priorities", flags, RED),
            ]:
                box(ws, 38, j, w, title, 11, color, bold=True)
                for i, line in enumerate(lines[:3] or ["Insufficient supporting evidence"], 39):
                    label(ws, i, j, w, line)
        ai = r["brief"] and r["brief"]["mode"].startswith("Generative")
        panel(s, 25, 29, 12, 12, "AI interpretation" if ai else "Local interpretation")
        summary = r["brief"]["text"].split("\n\n")[0] if ai else r["written"]["Executive summary"]
        box(s, 26, 29, 12, shorten(summary, width=185, placeholder="…"), 10, GREY, height=5)
        box(s, 31, 29, 12, "Growth opportunity to test", 11, BLUE, bold=True)
        box(
            s,
            32,
            29,
            12,
            "Check whether loan growth preserves asset quality."
            if self.bank
            else "Check whether sales growth can improve margins and translate into operating cash.",
            10,
            GREY,
            height=4,
        )
        box(s, 38, 29, 12, "Research conclusion", 11, NAVY, bold=True)
        box(
            s,
            39,
            29,
            12,
            risks[0]["Implication"]
            if risks and flags
            else "Review source coverage before relying on the screens.",
            10,
            GREY,
            height=3,
        )

    def sensitivity(self):
        ws = self.v
        model = self.r["model"]
        p = model["inputs"]
        panel(ws, 12, 16, 12, 12, "DCF   /   ₹ per share")
        for j, title, key, rule in [
            (16, "WACC", "wacc", "AND(ISNUMBER(P14),P14>0,P14<=1,P14>V14)"),
            (22, "Terminal growth", "terminal", "AND(ISNUMBER(V14),V14>-1,V14<P14)"),
        ]:
            label(ws, 13, j, 6, title)
            c = value(box(ws, 14, j, 6, "", 12, BLUE, PALE, True, "center"), p[key] / 100, PCT)
            dv = DataValidation(type="custom", formula1=rule, showErrorMessage=True)
            dv.error = (
                "Use percentages. WACC must be positive, at most 100% and above terminal growth (> -100%)."
            )
            ws.add_data_validation(dv)
            dv.add(c)
        for i, x in enumerate(model["result"]["forecast"]["FCFF"], 1):
            ws[f"AP{i}"] = x
        ws["AP6"] = p["cash"] + p["assets"] - p["debt"] - p["claims"]
        ws["AP7"] = p["shares"]
        label(ws, 16, 16, 12, "WACC ↓    /    terminal growth →    •    ± 0.5 pp steps")
        for i, (rate, line) in enumerate(model["grid"].iterrows(), 18):
            w = "P" + str(i)
            self.formula(
                box(ws, i, 16, 2, "", 9, BLUE, align="center"),
                f'IF(ISNUMBER(P14),P14+({i - 20})/200,"—")',
                rate / 100,
                "0.0%",
            )
            for k, (growth, price) in enumerate(line.items()):
                j = 18 + k * 2
                g = col(j) + "17"
                if i == 18:
                    self.formula(
                        box(ws, 17, j, 2, "", 9, BLUE, align="center"),
                        f'IF(ISNUMBER(V14),V14+({k - 2})/200,"—")',
                        growth / 100,
                        "0.0%",
                    )
                ev = f"NPV({w},AP1:AP5)+AP5*(1+{g})/({w}-{g})/(1+{w})^5"
                addr = col(43 + k) + str(i)
                self.formula(ws[addr], f'IFERROR(IF(AND({w}>0,{w}<=1,{g}>-1,{g}<{w}),{ev},"—"),"—")', None)
                expr = f'IFERROR(IF(AND(ISNUMBER({addr}),{addr}>0,{addr}+AP6>0),({addr}+AP6)/AP7,"—"),"—")'
                self.formula(
                    box(ws, i, j, 2, "", 10, NAVY, bold=i == 20 and k == 2, align="center"),
                    expr,
                    number(price),
                    "#,##0.00",
                )
        heat(ws, "R18:AA22")
        label(ws, 23, 16, 12, "Edit blue rates   /   centre = intrinsic value")

    def valuation(self):
        ws, r, o = self.v, self.r, self.o
        model = r["model"]
        peers = list(r["peers"])[:6]
        methods = {
            x["Multiple"]: number(x.get("Implied ₹"))
            for x in r["relative"]
            if number(x.get("Implied ₹")) is not None
        }
        method = next(iter(methods), None)
        intrinsic = model.get("result", {}).get("price")
        gap = intrinsic / self.price - 1 if intrinsic and self.price else None
        self.kpi(ws, 0, "Market price", self.price, MONEY, "Latest quote")
        if model:
            self.sensitivity()
            self.kpi(ws, 1, "Intrinsic value", intrinsic, MONEY, "FCFF   /   estimate", "V20")
            self.kpi(ws, 2, "Implied gap", gap, PCT, "DCF vs quote", 'IFERROR(K8/C8-1,"—")')
            self.kpi(ws, 3, "WACC", model["inputs"]["wacc"] / 100, PCT, "Scenario input", safe("P14"))
        else:
            panel(ws, 12, 16, 12, 12, "Fiscal valuation   /   DCF unavailable")
            box(ws, 13, 16, 12, r["restriction"], 10, GREY, height=4)
            for i, key in enumerate(["P/B", "P/E", "ROE", "ROA"], 18):
                stat(
                    ws,
                    i,
                    16,
                    12,
                    key,
                    scaled(r["annual"].get(key), 100 if key.startswith("R") else 1),
                    PCT if key.startswith("R") else MULT,
                )
            for k, key in enumerate(["P/B", "P/E", "ROE"], 1):
                self.kpi(
                    ws,
                    k,
                    key,
                    scaled(r["annual"].get(key), 100 if k == 3 else 1),
                    PCT if k == 3 else MULT,
                    "Fiscal base",
                )
        self.kpi(
            ws,
            4,
            "Peer " + (method or "valuation"),
            methods.get(method),
            MONEY,
            "Matched median   /   estimate",
        )
        panel(o, 25, 29, 12, 12, "Valuation snapshot")
        stat(o, 27, 29, 12, "Fiscal P/E", r["annual"].get("P/E"), MULT)
        stat(o, 28, 29, 12, "Fiscal P/B", r["annual"].get("P/B"), MULT)
        stat(o, 30, 29, 12, "Peer " + (method or "value"), methods.get(method), MONEY)
        for i, title, addr, x, fmt in [
            (32, "DCF estimate", "K8", intrinsic, MONEY),
            (33, "Implied gap", "S8", gap, PCT),
        ]:
            c = stat(o, i, 29, 12, title, x, fmt)
            if model:
                self.formula(c, f"'Valuation & Peers'!{addr}", x, fmt)
        label(
            o, 35, 29, 12, "Scenario inputs   /   Valuation & Peers" if model else "No supported DCF scenario"
        )
        panel(ws, 12, 2, 13, 12, "Price comparison   /   ₹ per share")
        rows = (
            ([["Market", self.price]] if self.price else [])
            + ([["DCF", intrinsic]] if model else [])
            + list(methods.items())
        )
        data(ws, 10, ["Method", "Price"], rows)
        if model:
            self.formula(ws["AQ12" if self.price else "AQ11"], 'IF(ISNUMBER(K8),K8,"")', intrinsic)
        if len(rows) > 1:
            plot(ws, ws, (13, 2, 13, 11), 11, 10 + len(rows), [43], "bar", category=42)
        else:
            self.history_plot(ws, (13, 2, 13, 11), ["P/B", "P/E"], "Fiscal multiples   /   ×")
        keys = ["Revenue growth", "ROE", "Operating margin", "P/E", "Debt / equity"]
        panel(ws, 25, 2, 26, 12, "Industry comparison   /   matched fiscal year")
        for j, w, key in zip(
            [2, 10, 14, 17, 21, 24],
            [8, 4, 3, 4, 3, 4],
            ["Issuer", "Sales YoY", "ROE", "Op. margin", "P/E", "D/E"],
        ):
            box(ws, 26, j, w, key, 10, BLUE, PALE, True, "center")
        for i, sym in enumerate([r["symbol"]] + peers, 27):
            row = r["annual"] if i == 27 else r["peers"][sym]
            label(ws, i, 2, 8, r["name"] if i == 27 else row.get("Issuer", sym))
            for k, (j, w) in enumerate([(10, 4), (14, 3), (17, 4), (21, 3), (24, 4)]):
                value(
                    box(ws, i, j, w, "", 10, align="center"),
                    scaled(row.get(keys[k]), 100 if k < 3 else 1),
                    PCT if k < 3 else MULT,
                )
        label(
            ws,
            35,
            2,
            26,
            f"{len(r['peers'])} matched peers   •   Up to six shown   •   Check reporting scope and currency. A single peer is limited evidence.",
        )
        if peers:
            select(ws, 40, "Compare with", peers, "PeerTicker", peers[0])
            data(ws, 26, ["Ticker"], [[x] for x in [r["symbol"]] + peers])
            for j, head in enumerate(("Issuer", "ROE", "Op. margin", "P/E", "P/B"), 43):
                ws.cell(26, j, head)
            for i, sym in enumerate([r["symbol"]] + peers, 27):
                row = r["annual"] if i == 27 else r["peers"][sym]
                ws.cell(i, 48, number(row.get("P/B")))
            for i in [27, 28]:
                idx = "1" if i == 27 else f"MATCH(PeerTicker,AP27:AP{27 + len(peers)},0)"
                for k, x in enumerate(["AP", "N", "Q", "U", "AV"], 43):
                    term = f"INDEX({x}27:{x}{27 + len(peers)},{idx})"
                    self.formula(ws.cell(i, k), term if k == 43 else safe(term), ws[x + str(i)].value)
            peer_fields = {44: "ROE", 45: "Operating margin", 46: "P/E", 47: "P/B"}
            for i, title, cols, fmt in [
                (12, "Profitability", [44, 45], "0%"),
                (25, "Fiscal multiples", [46, 47], "0.0"),
            ]:
                panel(ws, i, 29, 12, 12, title + "   /   selected peer")
                available = [
                    k
                    for k in cols
                    if number(self.cache[4][col(k) + "27"]) is not None
                    and all(number(r["peers"][sym].get(peer_fields[k])) is not None for sym in peers)
                ]
                plot(ws, ws, (i + 1, 29, 12, 11), 27, 28, available, "col", fmt, 43)
        else:
            self.history_plot(ws, (13, 29, 12, 11), ["ROE", "ROA"], "Historical profitability")
            self.history_plot(
                ws,
                (26, 29, 12, 11),
                ["Net profit margin", "Operating margin"] if not self.bank else ["eps"],
                "Historical margins" if not self.bank else "EPS   /   " + str(self.b.source.currency),
            )
            label(
                ws,
                34,
                2,
                26,
                "No eligible peers. Rows below the issuer show its own prior fiscal results for context.",
            )
            for i, d in enumerate(reversed(self.dates[:-1]), 28):
                past = peer_metrics(self.b, d)
                label(ws, i, 2, 8, "FY " + str(d.date()))
                for k, (j, w) in enumerate([(10, 4), (14, 3), (17, 4), (21, 3), (24, 4)]):
                    value(
                        box(ws, i, j, w, "", 10, align="center"),
                        scaled(past.get(keys[k]), 100 if k < 3 else 1),
                        PCT if k < 3 else MULT,
                    )
            label(ws, 40, 2, 7, "No eligible peers")
        box(ws, 38, 10, 31, "Interpretation   /   estimates depend on assumptions", 11, NAVY, bold=True)
        label(
            ws,
            39,
            10,
            31,
            ("At export   /   " + r["label"])
            if r["label"]
            else (
                "Fiscal FCFF scenario. The quote and fiscal base can have different dates."
                if model
                else r["restriction"]
            ),
        )
        c = label(ws, 40, 10, 31, "Review earnings quality and book value before comparing multiples.")
        if model:
            self.formula(
                c,
                'IF(ISNUMBER(S8),IF(S8>0,"DCF exceeds the quote.",IF(S8<0,"DCF is below the quote.","DCF matches the quote.")),"Check rates, bridge and quote availability.")',
                (
                    "DCF exceeds the quote."
                    if gap > 0
                    else "DCF is below the quote."
                    if gap < 0
                    else "DCF matches the quote."
                )
                if gap is not None
                else "Check rates, bridge and quote availability.",
            )
        panel(o, 38, 29, 12, 4)
        label(o, 38, 29, 12, "Source review   /   annual checks")
        for i, note in enumerate(r["reconciliation"][:3], 39):
            label(
                o,
                i,
                29,
                12,
                note.replace(" · Source difference. Review filing before reliance.", "   /   difference"),
            )

    def history_plot(self, ws, area, keys, title):
        i, j, w, h = area
        panel(ws, i - 1, j, w, h + 1, title)
        start = {2: 40, 29: 50}[j] + i
        valid = [k for k in keys if any(v is not None for v in self.series.get(k, []))]
        if not valid and j == 2 and "eps" in self.series:
            label(ws, i, 2, w, "INR multiples unavailable   /   reported EPS follows")
            box(ws, i - 1, j, w, "EPS   /   " + str(self.b.source.currency), 12, NAVY, bold=True)
            area = (i + 1, j, w, h - 1)
            valid = ["eps"]
        single = any(sum(v is not None for v in self.series[x]) == 1 for x in valid)
        data(
            ws,
            start,
            ["Year"] + valid,
            [[d.strftime("%b %y")] + [self.series[x][a] for x in valid] for a, d in enumerate(self.dates)],
        )
        plot(
            ws,
            ws,
            area,
            start + 1,
            start + len(self.dates),
            list(range(43, 43 + len(valid))),
            "col" if single else "line",
            "0.00" if valid == ["eps"] and j == 2 else "0.0" if j == 2 or "eps" in keys else "0%",
            42,
        )


def workbook(r):
    dashboard = Dashboard(r)
    dashboard.annual()
    dashboard.market()
    dashboard.valuation()
    dashboard.research()
    out = BytesIO()
    dashboard.book.save(out)
    return finish(out.getvalue(), dashboard.cache, dashboard.sparks)
