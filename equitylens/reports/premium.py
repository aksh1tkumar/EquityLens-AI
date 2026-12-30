"""Financial labels and conditional formatting for the five Excel dashboards."""

from openpyxl.formatting.rule import ColorScaleRule, DataBarRule

LABELS = {
    "revenue": "Revenue",
    "profit": "Net profit",
    "pat": "PAT",
    "eps": "EPS",
    "ebitda": "EBITDA",
    "cfo": "Operating cash",
    "fcf": "Free cash",
    "capex": "Capex",
    "equity": "Equity",
    "assets": "Assets",
    "Operating margin": "Operating",
    "EBITDA margin": "EBITDA",
    "Net profit margin": "Net",
    "nii": "Net interest income",
    "deposits": "Deposits",
    "loans": "Loans",
    "debt": "Debt",
    "cash": "Cash",
}


def safe(expr):
    return f'IFERROR(IF(ISNUMBER({expr}),{expr},"—"),"—")'


def heat(ws, range_, diverging=False):
    ws.conditional_formatting.add(
        range_,
        ColorScaleRule(
            start_type="min",
            start_color="FFE0E2" if diverging else "EFF6FF",
            mid_type="num" if diverging else "percentile",
            mid_value=0 if diverging else 50,
            mid_color="FFFFFF" if diverging else "BAD8FF",
            end_type="max",
            end_color="79B2FE",
        ),
    )


def bars(ws, addr, maximum=20):
    ws.conditional_formatting.add(
        addr,
        DataBarRule(
            start_type="num", start_value=0, end_type="num", end_value=maximum, color="8DB8FD", showValue=True
        ),
    )
