"""One-variable, deterministic stress tests. Never overwrite a saved model."""

import re

from equitylens.analytics.valuation import dcf
from equitylens.data.market import number

DRIVERS = {
    "wacc": r"\bwacc\b|discount rate",
    "terminal": r"terminal growth",
    "growth": r"\bgrowth\b",
    "borrowing": r"borrowing (?:cost|rate)|interest rate|cost of debt",
    "margin": r"operating margins?",
    "capex": r"capex|capital expenditure",
    "debt": r"\bdebt\b",
    "revenue": r"\brevenue\b|\bsales\b",
}
MISSING = "Insufficient information for reliable analysis. Check the annual inputs and sector."


def parse(question):
    q = question.lower().replace("percentage-point", "percentage point").replace("percentage–point", "percentage point")
    driver = next((k for k, p in DRIVERS.items() if re.search(p, q)), None)
    nums = re.findall(r"([-+]?\d+(?:\.\d+)?)\s*(?:%|percentage points?|percent\b|pp\b)", q)
    if not driver or len(nums) not in (1, 2) or len(re.findall(r"\d+(?:\.\d+)?", q)) != len(nums):
        raise ValueError("Specify one change in percent or percentage points, such as revenue down 10%.")
    if driver in ("revenue", "debt", "capex") and re.search(r"percentage point|\bpp\b", q):
        raise ValueError("Use a proportional percentage for this amount.")
    if len(nums) == 2:
        if driver not in ("wacc", "growth", "terminal") or "from" not in q or " to " not in q:
            raise ValueError("Use one driver at a time. Only DCF rates support from and to.")
        return driver, float(nums[1]) - float(nums[0]), float(nums[0])
    if re.search(r"\b(to|at|from)\s*[-+]?\d", q):
        raise ValueError("Specify the change by an amount, or give both DCF rates.")
    decrease = re.search(r"declin|fall|reduc|down|lower|decreas|drop|cut|shrink|worsen|compress", q)
    increase = re.search(r"increas|rises?|grow[s ]|up\b|higher|improv|expand|jump", q)
    if (decrease and increase) or (not decrease and not increase and nums[0][0] not in "+-"):
        raise ValueError("Indicate whether the assumption rises or falls.")
    if increase and nums[0].startswith("-"):
        raise ValueError("The direction conflicts with the sign.")
    return driver, -abs(float(nums[0])) if decrease else float(nums[0]), None


def scenario(record, question):
    key, delta, start = parse(question)
    book = record["book"]
    if not book.dates or not book.industrial or not -100 <= delta <= 100:
        raise ValueError(MISSING)
    row = book.rows[book.dates[-1]]
    currency = book.source.currency

    def fact(name, positive=False):
        val = number(row.get(name), positive=positive)
        if val is None:
            raise ValueError(MISSING)
        return val

    if key in ("wacc", "growth", "terminal"):
        if not record["model"]:
            raise ValueError(record["restriction"])
        params = record["model"]["inputs"].copy()
        original = params[key] if start is None else start
        params[key] = original
        old = dcf(**params)["price"]
        new = dcf(**(params | {key: original + delta}))["price"]
        label = "Intrinsic value per share"
        rule = (f"{key.upper()} {original:g}% → {original + delta:g}%. Re-discount five years of FCFF and terminal "
                "value. Hold every other saved model input fixed. This estimates valuation sensitivity.")
    elif key == "margin":
        sales = fact("revenue", True)
        old = fact("operating")
        new = old + sales * delta / 100
        label = "Operating profit"
        rule = (f"Operating margin {100*old/sales:.2f}% → {100*new/sales:.2f}%. "
                "Fixed sales × revised margin. No tax or financing effect assumed.")
    elif key == "borrowing":
        old = fact("interest")
        debt = fact("debt", True)
        new = old + debt * delta / 100
        if old < 0 or new < 0:
            raise ValueError(MISSING)
        label = "Annual interest expense"
        rule = (f"Borrowing cost change {delta:+g} pp × closing debt {debt:,.2f}. "
                "Assume all debt reprices for a full year. Higher interest reduces pre-tax profit equally.")
    elif key == "capex":
        capex = fact("capex")
        if capex > 0:
            raise ValueError(MISSING)
        old = fact("fcf")
        new = fact("cfo") + capex * (1 + delta / 100)
        label = "Free cash flow"
        rule = (f"Capital spending {abs(capex):,.2f} → {abs(capex)*(1+delta/100):,.2f}. "
                "Fixed operating cash less revised spending measures remaining cash.")
    else:
        old = fact(key, True)
        new = old * (1 + delta / 100)
        label = key.title()
        rule = (f"Original × (1 {delta/100:+g}). Other balances fixed. " +
                ("Recheck debt service and repayment funding." if key == "debt"
                 else "Profit depends on how much cost changes with sales."))
    pct = f"{(new/old-1)*100:+.2f}%" if old > 0 else "not meaningful"
    return (f"Hypothetical · {label} ({currency})\nOriginal {old:,.2f} → revised {new:,.2f}\n"
            f"Change {new-old:+,.2f} ({pct})\n{rule} No forecast or saved input changed.")
