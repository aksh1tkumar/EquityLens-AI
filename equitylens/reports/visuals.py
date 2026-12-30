"""Reusable layout primitives for the five presentation sheets."""

from functools import lru_cache
from io import BytesIO

from openpyxl.chart import AreaChart, BarChart, DoughnutChart, LineChart, Reference
from openpyxl.chart.axis import ChartLines
from openpyxl.chart.series import DataPoint
from openpyxl.chart.shapes import GraphicalProperties
from openpyxl.chart.text import RichText
from openpyxl.drawing.image import Image
from openpyxl.drawing.spreadsheet_drawing import (
    AnchorMarker,
    OneCellAnchor,
    TwoCellAnchor,
)
from openpyxl.drawing.text import CharacterProperties, Paragraph, ParagraphProperties
from openpyxl.drawing.xdr import XDRPositiveSize2D
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter as col
from openpyxl.utils.units import pixels_to_EMU as px
from openpyxl.workbook.defined_name import DefinedName
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.worksheet.hyperlink import Hyperlink
from PIL import Image as Bitmap
from PIL import ImageDraw

from equitylens.reports.common import clean

BG, WHITE, BLUE, NAVY, PALE = "F3F7FC", "FFFFFF", "1554C0", "102A56", "E8F1FF"
GREEN, RED, GOLD, GREY, BORDER = "149456", "DC3545", "F59E0B", "64748B", "DFE7F1"
COLORS = ("2563EB", "18A6B8", "8064D8", "93BCFF", "F59E0B", "3478E5", "B8CAEA")
START = (2, 10, 18, 26, 34)
MONEY = '"₹"#,##0.00;[Red]("₹"#,##0.00); "₹"0.00'
AMT = "#,##0.00;[Red](#,##0.00);0.00"
PCT = "0.00%;[Red](0.00%);0.00%"
MULT = '0.00"×";[Red](0.00"×");0.00"×"'
DELTA = '"▲ "0.0%;"▼ "0.0%;0.0%'


@lru_cache(None)
def icon(kind):
    im = Bitmap.new("RGBA", (128, 128))
    pen = ImageDraw.Draw(im)
    ink = "#1554C0"
    pen.rounded_rectangle((0, 0, 127, 127), radius=32, fill="#E8F1FF")

    def line(*pts):
        pen.line(pts, fill=ink, width=7, joint="curve")

    if kind == "chart":
        line(24, 86, 54, 54, 72, 70, 103, 32)
        line(75, 32, 103, 32, 103, 59)
    elif kind == "ledger":
        pen.rounded_rectangle((28, 26, 99, 103), radius=9, outline=ink, width=7)
        for y in (47, 65, 83):
            line(44, y, 83, y)
    elif kind == "bank":
        line(22, 50, 64, 24, 106, 50, 22, 50)
        for x in (35, 64, 93):
            line(x, 56, x, 89)
        line(21, 98, 107, 98)
    elif kind == "target":
        for i in (24, 43):
            pen.ellipse((i, i, 128 - i, 128 - i), outline=ink, width=6)
        line(62, 66, 103, 24)
        line(85, 25, 103, 24, 103, 43)
    elif kind == "pie":
        pen.arc((26, 26, 102, 102), 0, 270, fill=ink, width=7)
        line(64, 26, 64, 64, 102, 64)
        pen.pieslice((34, 17, 112, 94), 270, 360, outline=ink, width=6)
    else:
        for x, y in ((27, 69), (54, 46), (81, 25)):
            pen.rounded_rectangle((x, y, x + 18, 101), radius=4, outline=ink, width=6)
    out = BytesIO()
    im.save(out, format="PNG")
    return out.getvalue()


def box(ws, i, j, width, text="", size=10, color=NAVY, bg=WHITE, bold=False, align="left", height=1):
    if width > 1 or height > 1:
        ws.merge_cells(start_row=i, end_row=i + height - 1, start_column=j, end_column=j + width - 1)
    c = ws.cell(i, j)
    c.value = clean(text)
    c.data_type = "s"
    c.fill = PatternFill("solid", fgColor=bg)
    c.font = Font(name="Calibri", size=size, bold=bold, color=color)
    c.alignment = Alignment(
        vertical="center",
        horizontal=align,
        indent=int(align != "center"),
        wrap_text=height > 1,
        shrink_to_fit=height == 1,
    )
    return c


def panel(ws, i, j, w, h, title=None):
    side = Side(style="thin", color=BORDER)
    for row in range(i, i + h):
        for x in range(j, j + w):
            c = ws.cell(row, x)
            c.fill = PatternFill("solid", fgColor=WHITE)
            c.border = Border(
                left=side if x == j else None,
                right=side if x == j + w - 1 else None,
                top=side if row == i else None,
                bottom=side if row == i + h - 1 else None,
            )
    if title:
        box(ws, i, j, w, title, 12, NAVY, WHITE, True)


def link(c, target):
    c.hyperlink = Hyperlink(ref=c.coordinate, location=f"'{target.title}'!A1", display=c.value)


def base(ws, r, sheets, idx):
    ws.sheet_view.showGridLines = False
    ws.sheet_view.showRowColHeaders = False
    ws.sheet_view.zoomScale = 75
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_setup.orientation = "landscape"
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.page_setup.fitToWidth = 1
    ws.page_margins.left = ws.page_margins.right = 0.18
    ws.page_margins.top = ws.page_margins.bottom = 0.2
    ws.page_margins.footer = ws.page_margins.header = 0.1
    ws.column_dimensions.group("AP", "CZ", hidden=True)
    ws.freeze_panes = "A6"
    ws.sheet_properties.tabColor = BLUE
    ws.print_area = "A1:AO44"
    ws.page_setup.fitToHeight = 1
    ws.print_options.horizontalCentered = True
    ws.print_options.verticalCentered = True
    ws.oddFooter.left.text = ""
    for j in range(1, 42):
        ws.column_dimensions[col(j)].width = 1.55 if j % 8 == 1 else 5.1
    for i in range(1, 45):
        ws.row_dimensions[i].height = {2: 24, 3: 17, 5: 22, 7: 21, 8: 26, 9: 16, 10: 16, 12: 21, 25: 21}.get(
            i, 6 if i in (1, 4, 6, 11, 24, 37, 42) else 14
        )
        for j in range(1, 42):
            ws.cell(i, j).fill = PatternFill("solid", fgColor=BG)
    box(ws, 2, 2, 7, "EquityLens AI", 16, BLUE, WHITE, True)
    box(ws, 3, 2, 7, ws.title.upper(), 9, GREY, WHITE, True)
    box(ws, 2, 9, 20, f"{r['name']}    /    {r['symbol']}    ·    {r['exchange']}", 18, NAVY, WHITE, True)
    box(
        ws,
        3,
        9,
        20,
        f"{r['sector'] or '—'}  /  {r['industry'] or '—'}    •    FY {r['fy']}    •    {r['unit']}    •    {r['basis']}",
        10,
        GREY,
    )
    box(ws, 2, 29, 12, f"Snapshot   {r['generated']:%d %b %Y  ·  %H:%M IST}", 11, BLUE, WHITE, True, "right")
    box(ws, 3, 29, 12, "Developed by Akshit Kumar", 10, GREY, WHITE, False, "right")
    for k, (label, no) in enumerate((s.title, n) for n, s in enumerate(sheets)):
        link(
            box(
                ws,
                5,
                START[k],
                7,
                label,
                11,
                WHITE if k == idx else BLUE,
                BLUE if k == idx else WHITE,
                True,
                "center",
            ),
            sheets[no],
        )


def card(ws, j, title, kind):
    panel(ws, 7, j, 7, 4)
    im = Image(BytesIO(icon(kind)))
    im.anchor = OneCellAnchor(
        _from=AnchorMarker(col=j - 1, row=6, colOff=px(7), rowOff=px(7)),
        ext=XDRPositiveSize2D(px(27), px(27)),
    )
    ws.add_image(im)
    box(ws, 7, j + 1, 6, title, 10, GREY, WHITE, True)


def select(ws, row, label, options, name, default=None):
    box(ws, row - 1, 2, 7, label, 10, GREY, WHITE, True)
    opts = list(options)
    c = box(ws, row, 2, 7, default or (opts[-1] if opts else "Unavailable"), 11, BLUE, PALE, True)
    if len(opts) > 1:
        dv = DataValidation(type="list", formula1='"' + ",".join(opts) + '"', showErrorMessage=True)
        dv.error = "Choose an available entry."
        ws.add_data_validation(dv)
        dv.add(c)
    if opts:
        ws.parent.defined_names.add(DefinedName(name, attr_text=f"'{ws.title}'!$B${row}"))
    return c


def labels():
    props = CharacterProperties(sz=950, solidFill=GREY)
    return RichText(p=[Paragraph(pPr=ParagraphProperties(defRPr=props), endParaRPr=props)])


def plot(
    ws, source, area, first, last, columns, kind="line", fmt="#,##0", category=1, legend=True, palette=COLORS
):
    """Coordinate anchors keep charts inside panels at different display scales."""
    i, j, w, h = area
    if not columns or last < first:
        box(ws, i + 1, j, w, "Insufficient comparable history", 11, GREY, align="center")
        return
    ring = kind in ("gauge", "ring")
    fig = (
        DoughnutChart()
        if ring
        else AreaChart()
        if kind == "area"
        else LineChart()
        if kind == "line"
        else BarChart()
    )
    fig.display_blanks = "gap"
    fig.visible_cells_only = False
    for k, c in enumerate(columns):
        fig.add_data(Reference(source, min_col=c, min_row=first - 1, max_row=last), titles_from_data=True)
        s = fig.series[-1]
        color = palette[k % len(palette)]
        if kind == "line":
            s.graphicalProperties.line.solidFill = color
            s.graphicalProperties.line.width = 29000
            s.smooth = False
            if last - first < 8:
                s.marker.symbol = "circle"
                s.marker.size = 5
                s.marker.graphicalProperties.solidFill = color
                s.marker.graphicalProperties.line.solidFill = color
        else:
            if kind in ("col", "bar"):
                s.invertIfNegative = False
            s.graphicalProperties.solidFill = color
            s.graphicalProperties.line.noFill = True
        if kind == "area":
            s.graphicalProperties.solidFill = "CFE3FF"
            s.graphicalProperties.line.solidFill = color
            s.graphicalProperties.line.width = 24000
            s.graphicalProperties.line.noFill = False
    fig.set_categories(Reference(source, min_col=category, min_row=first, max_row=last))
    if ring:
        fig.firstSliceAng = 270
        fig.holeSize = 76 if kind == "gauge" else 68
        for k in range(last - first + 1):
            pt = DataPoint(idx=k)
            pt.graphicalProperties.solidFill = palette[k % len(palette)]
            pt.graphicalProperties.line.noFill = True
            fig.series[0].data_points.append(pt)
    else:
        if kind in ("col", "bar"):
            fig.type = kind
            fig.gapWidth = 65
            fig.grouping = "clustered"
            fig.overlap = 0
        for ax in (fig.x_axis, fig.y_axis):
            ax.txPr = labels()
            ax.spPr = GraphicalProperties()
            ax.spPr.line.noFill = True
            ax.tickLblPos = "low"
            ax.delete = False
        fig.y_axis.numFmt = fmt
        grid = GraphicalProperties()
        grid.line.solidFill = "E9EFF7"
        grid.line.width = 9000
        fig.y_axis.majorGridlines = ChartLines(spPr=grid)
        if last - first > 10:
            fig.x_axis.tickLblSkip = 4
    if not legend or len(columns) == 1:
        fig.legend = None
    else:
        fig.legend.position = "b"
        fig.legend.overlay = False
        fig.legend.txPr = labels()
    fig.graphical_properties = GraphicalProperties(solidFill=WHITE)
    fig.graphical_properties.line.noFill = True
    fig.anchor = TwoCellAnchor(
        _from=AnchorMarker(col=j - 1, row=i - 1, colOff=px(5), rowOff=px(2)),
        to=AnchorMarker(col=j + w - 1, row=i + h - 1, colOff=-px(5), rowOff=-px(3)),
    )
    ws.add_chart(fig)
