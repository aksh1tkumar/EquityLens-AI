"""Experimental, configurable evidence screens. Scores are not ratings."""

from dataclasses import dataclass
from statistics import median, stdev

import pandas as pd

from equitylens.analytics.peers import metrics
from equitylens.analytics.statements import previous
from equitylens.data.market import number

GROUPS = {
    "Profitability": ("ROE", "ROCE", "Operating margin", "Net profit margin"),
    "Financial stability": ("Debt / equity", "Interest coverage", "Current ratio", "Net debt / EBITDA"),
    "Growth": ("Revenue growth", "Profit growth", "3Y revenue CAGR", "Growth consistency"),
    "Cash flow quality": ("CFO", "FCF", "CFO / net income", "Cash consistency"),
    "Valuation": ("P/E", "P/B", "EV / EBITDA", "EV / revenue"),
}
FINANCE = {"Profitability": ("ROE", "ROA"), "Financial stability": ("Gross NPA ratio", "Net NPA ratio", "Capital adequacy"),
           "Growth": GROUPS["Growth"], "Cash flow quality": (), "Valuation": ("P/E", "P/B")}
LOW = {"P/E", "P/B", "EV / EBITDA", "EV / revenue", "Debt / equity", "Net debt / EBITDA",
       "Gross NPA ratio", "Net NPA ratio"}
POSITIVE = set(GROUPS["Profitability"] + GROUPS["Growth"][:3] + GROUPS["Cash flow quality"][:3]
               + ("Interest coverage", "ROA"))
WEIGHTS = {k: 20 for k in GROUPS}
BANDS = ((80, "Strong"), (65, "Relatively Strong"), (50, "Moderate"), (35, "Below benchmarks"), (0, "Low benchmark score"))


@dataclass(frozen=True)
class Settings:
    minimum_coverage: float = .80
    category_coverage: float = .50
    tolerance: float = .05
    minimum_comparisons: int = 2
    consistency_full: int = 3
    consistency_partial: int = 2
    cagr_reference: float = 0


def evaluate(current, history, industrial=True, peer_rows=(), settings=Settings()):
    """history is the previous three exact annual slots, newest first."""
    breakdown, scores = [], {}
    groups = GROUPS if industrial else FINANCE
    for group, keys in groups.items():
        points = []
        for key in keys:
            lower = key in LOW
            val = number(current.get(key))
            ref, basis, mark = None, "Own prior annual median", None
            if key in ("Growth consistency", "Cash consistency"):
                check = "Revenue growth" if key == "Growth consistency" else "CFO"
                values = [number(row.get(check)) for row in [current, *history[:2]]]
                basis = "Positive years out of three"
                if len(values) == 3 and None not in values:
                    val = sum(v > 0 for v in values)
                    mark = 1 if val >= settings.consistency_full else .5 if val >= settings.consistency_partial else 0
            elif key == "3Y revenue CAGR":
                basis = "Positive three-year growth"
                ref = settings.cagr_reference
                if val is not None:
                    mark = float(val > ref)
            else:
                def samples(rows):
                    return [v for row in rows if (v := number(row.get(key))) is not None]
                refs = samples(history)
                if group == "Valuation" and len(samples(peer_rows)) >= settings.minimum_comparisons:
                    refs, basis = samples(peer_rows), "Matched industry peer median"
                if len(refs) >= settings.minimum_comparisons:
                    ref = median(refs)
                    if val is not None:
                        gap = (ref-val) if lower else (val-ref)
                        mark = .5 if abs(gap) <= settings.tolerance*abs(ref) else float(gap > 0)
                        if key in POSITIVE and val <= 0:
                            mark = 0
            if mark is not None:
                points.append(mark)
            breakdown.append({"Category": group, "Metric": key, "Actual": val, "Reference": ref,
                              "Basis": basis, "Better": "Lower" if lower else "Higher",
                              "Credit %": mark*100 if mark is not None else None})
        scores[group] = (WEIGHTS[group]*sum(points)/len(points)
                         if points and len(points)/len(keys) >= settings.category_coverage else None)
    coverage = sum(x["Credit %"] is not None for x in breakdown)/sum(map(len, GROUPS.values()))
    total = None
    if industrial and coverage >= settings.minimum_coverage and None not in scores.values():
        total = round(sum(scores.values()), 1)
    label = next((s for floor, s in BANDS if total is not None and total >= floor), "Insufficient coverage")
    return dict(total=total, label=label, scores=scores, coverage=100*coverage, breakdown=breakdown,
                strengths=[r["Metric"] for r in breakdown if r["Credit %"] == 100],
                weaknesses=[r["Metric"] for r in breakdown if r["Credit %"] == 0])


def assess(book, peer_rows=()):
    if not book.dates:
        return evaluate({}, [{}, {}, {}])
    day = book.dates[-1]
    earlier = [previous(day, n) for n in (12, 24, 36)]
    history = [metrics(book, d) if d in book.rows else {} for d in earlier]
    return evaluate(metrics(book, day), history, book.industrial, peer_rows)


def risks(book, prices, ownership, origin, news, timestamp):
    result = []
    day = book.dates[-1] if book.dates else None
    prior = previous(day, 12) if day is not None else None
    now = metrics(book, day) if day is not None else {}
    past = metrics(book, prior) if prior in book.rows else {}
    source = f"Yahoo FY {day.date()} vs {prior.date()}" if day is not None else "Annual data unavailable"

    def add(category, metric, x, old, limits, meaning, source=source, reverse=False, suffix=""):
        x, old = number(x), number(old)
        level = "Insufficient information"
        if x is not None and limits:
            level = "High" if x >= limits[1] else "Moderate" if x >= limits[0] else "Low"
            if reverse:
                level = "High" if x < limits[0] else "Moderate" if x < limits[1] else "Low"
        def fmt(v):
            return f"{v:.2f}{suffix}" if v is not None else "—"
        result.append(dict(Category=category, Level=level, Evidence=f"{metric} · {fmt(x)}",
                           Comparison=fmt(old), Implication=meaning, Source=source))

    for category, key, limits, reverse, note in [
        ("Liquidity", "Current ratio", (1, 1.5), True, "Check near-term obligations."),
        ("Solvency", "Interest coverage", (1.5, 3), True, "Review debt servicing capacity."),
        ("Cash conversion", "CFO / net income", (.6, 1), True, "Inspect working capital and exceptional items."),
        ("Leverage", "Net debt / EBITDA", (2, 4), False, "Check refinancing and maturity concentration.")]:
        add(category, key, now.get(key), past.get(key), limits, note, reverse=reverse, suffix="×")
    if day is not None and book.rows[day].get("equity", 1) <= 0:
        result[1].update(Level="High", Evidence="Non-positive shareholder equity", Comparison="—")
    key = "Net profit margin" if book.industrial else "ROA"
    change = None
    if now.get(key) is not None and past.get(key) is not None:
        change = now[key] - past[key]
    add("Profitability", key + " change", change, None, (-3, 0), "Check persistence of declines.", reverse=True, suffix=" pp")
    if past.get(key) is not None and now.get(key) is not None:
        result[-1]["Comparison"] = f"{past[key]:.2f}% → {now[key]:.2f}%"
    profits = [book.rows.get(previous(day, n), {}).get("profit") for n in (0, 12, 24)] if day is not None else []
    cv = None
    if profits and None not in profits and sum(profits) > 0:
        cv = 300*stdev(profits)/sum(profits)
    add("Earnings volatility", "3Y profit CV", cv, None, (20, 50), "Check earnings predictability.",
        f"Yahoo · three FY through {day.date()}" if day is not None else source, suffix="%")
    pe = now.get("P/E")
    old_pe = past.get("P/E")
    add("Valuation", "P/E expansion", 100*(pe/old_pe-1) if old_pe and pe else None, None, (15, 40),
        "Compare multiple expansion with growth.", suffix="%")
    if old_pe and pe:
        result[-1]["Comparison"] = f"{old_pe:.2f}× → {pe:.2f}×"
    shares = book.rows.get(day, {}).get("shares")
    old = book.rows.get(prior, {}).get("shares")
    add("Potential dilution", "Share count change", 100*(shares/old-1) if shares and old and old>0 else None,
        None, (2, 10), "Check splits, bonus issues and consideration before inferring dilution.", suffix="%")
    for category, key, limits, note in [
        ("Market volatility", "Volatility %", (25, 45), "Stress-test trading variability."),
        ("Historical drawdown", "Maximum drawdown %", (30, 60), "Examine prior peak-to-trough losses.")]:
        values = prices[key].abs() if not prices.empty else pd.Series(dtype=float)
        add(category, key, values.iloc[-1] if len(values) else None, values.iloc[-21] if len(values)>20 else None,
            limits, note, f"Yahoo {prices.index[-1].date()} vs 20 bars earlier" if len(values) else "Yahoo unavailable", suffix="%")
    for category, key, limits in [("Promoter pledging", "pledged", (1, 20)), ("Concentration", "promoter", (50, 75))]:
        d = ownership.index[-1] if len(ownership) else None
        old = ownership[key].get(d-pd.offsets.QuarterEnd()) if d is not None else None
        add(category, key, ownership[key].iloc[-1] if d is not None else None, old, limits,
            "Review pledge terms." if key == "pledged" else "Check public float and voting control.",
            f"{origin} · {d.date()} vs prior quarter" if d is not None else "Disclosure unavailable", suffix="%")
    legal = [r for r in news if any("liability" in s for s in r["implications"])
             and (timestamp-r["time"]).days <= 90]
    add("Regulatory developments", "90-day headlines", len(legal) if legal else None, None,
        (1, 3) if legal else None, "Read original notices. Headline count measures review priority only.",
        f"News feed · {timestamp.date()}")
    if legal:
        result[-1]["Evidence"] += " · " + legal[0]["title"]
        result[-1]["Source"] = f"{legal[0]['publisher']} · {legal[0]['time'].date()}"
    return result
