"""Annual FCFF model. Inputs use percentages, full currency amounts and share counts."""

from math import isfinite
from statistics import median

import pandas as pd

from equitylens.analytics.statements import previous
from equitylens.data.market import number


def require(values):
    if any(number(v) is None for v in values):
        raise ValueError("Complete all required fields using finite values. No missing value is assumed to be zero.")


def cost_of_capital(rf, beta, premium, borrowing, tax, equity, debt):
    require([rf, beta, premium, borrowing, tax, equity, debt])
    if equity <= 0 or min(debt, premium, borrowing) < 0 or not 0 <= tax <= 100:
        raise ValueError("Check the tax rate, financing rates and capital structure.")
    weight = equity / (debt + equity)
    ke = rf + beta * premium
    rate = weight * ke + (1 - weight) * borrowing * (1 - tax/100)
    return {"Cost of equity": ke, "Equity weight": weight*100, "Debt weight": 100-weight*100, "WACC": rate}


def operating_capital(row):
    keys = ("ca", "cash", "liquid_investments", "cl", "current_funding")
    if all(k in row for k in keys):
        return row["ca"] - row["cash"] - row["liquid_investments"] - row["cl"] + row["current_funding"]


def history(book):
    result = []
    for d in book.dates:
        r = book.rows[d]
        prior = book.rows.get(previous(d, 12), {})
        rev = number(r.get("revenue"), positive=True)
        if not rev:
            continue
        old = number(prior.get("revenue"), positive=True)
        pbt = number(r.get("pbt"), positive=True)
        tax = r["tax"]/pbt*100 if pbt and "tax" in r else None
        da = r.get("da", r.get("cash_da"))
        capex = -r["capex"] if r.get("capex", 1) <= 0 else None
        wc = operating_capital(r)
        op = r.get("operating")
        result.append({"FY": d, "Revenue": rev, "Growth %": (rev/old-1)*100 if old else None,
                       "Operating margin %": op/rev*100 if op is not None else None,
                       "EBIT margin %": r["ebit"]/rev*100 if "ebit" in r else None,
                       "Tax %": tax if tax is not None and 0 <= tax <= 100 else None,
                       "D&A": da, "D&A %": da/rev*100 if da is not None and da >= 0 else None,
                       "Capex": capex, "Capex %": capex/rev*100 if capex is not None else None,
                       "Operating WC": wc, "WC %": wc/rev*100 if wc is not None else None, "FCF": r.get("fcf")})
    return pd.DataFrame(result)


RATES = {"growth": "Growth %", "margin": "EBIT margin %", "tax": "Tax %",
         "da": "D&A %", "capex": "Capex %", "wc": "WC %"}


def suggestions(frame):
    guesses = {}
    for key, col in RATES.items():
        values = frame.tail(3)[col].dropna()
        guesses[key] = round(median(values), 3) if len(values) >= 2 else None
    return guesses


def eligibility(book):
    if not book.industrial:
        return f"{book.sector} · Industrial FCFF is unsuitable. Review P/B, ROE, ROA, earnings and regulatory measures."
    if not book.annual or not book.dates or book.source.currency != "INR":
        return "A complete INR annual base is required. No exchange rate is assumed."
    r = book.rows[book.dates[-1]]
    if any(r.get(k, 0) <= 0 for k in ("profit", "equity", "ebit", "revenue", "shares")):
        return "The latest year needs positive revenue, equity, earnings, EBIT and closing shares. Avoid extrapolating losses."
    if r.get("debt", -1) < 0 or r.get("cash", -1) < 0:
        return "Financial debt or cash is missing or inconsistent."
    if len(history(book)) < 2:
        return "At least two reported revenue years are required."
    if r.get("fcf") is None or r["fcf"] <= 0:
        return "Latest free cash flow is missing or non-positive. A constant-margin terminal model needs a sustainable base."
    return ""


def dcf(*, revenue, opening_wc, growth, margin, tax, da, capex, wc, wacc, terminal,
        cash, assets, debt, claims, shares):
    require(locals().values())
    if not 0 < wacc <= 100 or not -100 < terminal < wacc:
        raise ValueError("WACC must be positive and greater than terminal growth. Terminal growth must exceed −100%.")
    if (min(revenue, shares, margin) <= 0 or not -100 < growth <= 100 or margin > 100 or
            not 0 <= tax <= 100 or min(da, capex, cash, assets, debt, claims) < 0 or max(da, capex) > 100):
        raise ValueError("Check revenue, shares, operating rates and the enterprise-to-equity bridge.")
    projected = []
    for year in range(1, 6):
        revenue *= 1 + growth/100
        ebit = revenue * margin/100
        taxes = ebit * tax/100
        depreciation = revenue * da/100
        spend = revenue * capex/100
        closing = revenue * wc/100
        delta = closing - opening_wc
        flow = ebit - taxes + depreciation - spend - delta
        discount = (1 + wacc/100) ** -year
        projected.append({"Year": f"Y{year}", "Revenue": revenue, "EBIT": ebit, "Tax": taxes, "NOPAT": ebit-taxes,
                          "D&A": depreciation, "Capex": spend, "Operating WC": closing, "Change in WC": delta,
                          "FCFF": flow, "Discount factor": discount, "PV of FCFF": flow*discount})
        opening_wc = closing
    if flow <= 0:
        raise ValueError("Year five FCFF must be positive for this perpetuity model.")
    tv = flow * (100 + terminal)/(wacc - terminal)
    pv = sum(r["PV of FCFF"] for r in projected)
    enterprise = pv + tv*discount
    equity = enterprise + cash + assets - debt - claims
    if min(enterprise, equity) <= 0 or not all(isfinite(v) for v in (enterprise, equity, equity/shares)):
        raise ValueError("Non-positive or invalid enterprise or equity value. Per-share estimate withheld.")
    return dict(forecast=pd.DataFrame(projected), pv=pv, terminal=tv, pv_terminal=tv*discount,
                contribution=100*tv*discount/enterprise, enterprise=enterprise, equity=equity, price=equity/shares)


def sensitivity(inputs):
    table = {}
    for dr in (-1, -.5, 0, .5, 1):
        for dg in (-1, -.5, 0, .5, 1):
            w, g = inputs["wacc"] + dr, inputs["terminal"] + dg
            try:
                estimate = dcf(**(inputs | {"terminal": g, "wacc": w}))["price"]
            except ValueError:
                estimate = None
            table.setdefault(g, {})[w] = estimate
    return pd.DataFrame(table).rename_axis("WACC %")
