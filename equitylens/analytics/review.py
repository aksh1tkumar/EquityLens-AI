"""Traceable comparisons. These rules identify review points, not investment ratings."""

from dataclasses import dataclass

from equitylens.analytics.statements import LABELS, PER_SHARE, COUNTS, previous


@dataclass(frozen=True)
class Thresholds:
    coverage: float = 1.5
    growth_gap: float = 20
    share_growth: float = 10
    unusual_change: float = 50
    current_ratio: float = 1.0


@dataclass(frozen=True)
class Flag:
    severity: str
    metric: str
    history: str
    trigger: str
    implication: str


def review(book, results, end, limits=Thresholds()):
    flags = []
    notes = {name: [] for name in ("Financial strengths", "Financial weaknesses",
                                     "Areas requiring attention", "Historical performance summary")}
    step = 12 if book.annual else 3
    dates = [previous(end, 2 * step), previous(end, step), end]

    def value(key, d):
        ratio = results.get(d, {}).get(key)
        v = ratio.value if ratio else book.rows.get(d, {}).get(key)
        return v if isinstance(v, (float, int)) else None

    def series(key, length):
        return [value(key, d) for d in dates[-length:]]

    def ready(key, length):
        return None not in series(key, length)

    def history(key, length):
        ratio = results.get(end, {}).get(key)
        unit = ratio.unit if ratio else book.unit
        if key in PER_SHARE:
            unit = book.source.currency
        if key in COUNTS:
            unit = "million shares"
        factor = 1e6 if key in COUNTS else book.scale if unit == book.unit else 1
        values = [f"{d:%d %b %Y}  {value(key, d) / factor:,.2f}" for d in dates[-length:]]
        return f"{LABELS.get(key, key)} ({unit}) · " + " → ".join(values)

    def flag(level, key, n, trigger, meaning, other=None):
        evidence = history(key, n)
        if other:
            evidence += " | " + history(other, n)
        flags.append(Flag(level, LABELS.get(key, key), evidence, trigger, meaning))

    def trend(key, n, rising=False):
        seq = series(key, n)
        return None not in seq and all((a < b if rising else a > b) for a, b in zip(seq, seq[1:]))

    def growth(key):
        a, b = series(key, 2)
        if a is None or b is None or a <= 0:
            return None
        return (b / a - 1) * 100

    def note(category, message, *keys, n=2):
        notes[category].append(message + " " + " | ".join(history(key, n) for key in keys))

    strengths, weaknesses, attention, summary = notes.keys()
    primary = "nii" if book.sector in ("Bank", "NBFC / credit") else "revenue"
    for key in (primary, "profit", "ROE"):
        if ready(key, 1):
            if ready(key, 2):
                a, b = series(key, 2)
                label = "Increased." if b > a else "Decreased." if b < a else "Unchanged."
                if key == "profit" and a < 0 < b:
                    label = "Moved from loss to profit."
                if key == "profit" and a > 0 > b:
                    label = "Moved from profit to loss."
                note(summary, label, key)
            else:
                note(summary, "Latest available observation.", key, n=1)

    declines = {
        primary: "A shrinking income base may put pressure on earnings.",
        "profit": "Less profit is available to ordinary shareholders.",
        "ROE": "Returns on the shareholders’ capital have fallen.",
    }
    if book.industrial:
        declines.update({"EBITDA margin": "Operating earnings before D&A represent less of each sale.",
                         "ROCE": "Each unit of capital employed generated a lower return."})
    for key, implication in declines.items():
        if trend(key, 3):
            flag("Medium", key, 3, "Two consecutive declines across three periods", implication)
            note(weaknesses, "Declined in both intervals.", key, n=3)
        if trend(key, 3, rising=True) and value(key, end) > 0:
            note(strengths, "Increased in both intervals.", key, n=3)

    if ready("equity", 1) and value("equity", end) < 0:
        flag("High", "equity", 1, "Shareholders’ equity below zero", "Check the capital position before using equity multiples.")
        note(attention, "Negative shareholders’ equity.", "equity", n=1)
    if (dilution := growth("shares")) is not None and dilution > limits.share_growth:
        flag("Low", "shares", 2, f"Share count rose {dilution:.1f}% (above {limits.share_growth:g}%)",
             "Check splits and bonus issues before concluding that shareholders were diluted.")
    for key in (primary, "profit", "assets"):
        delta = growth(key)
        if delta is not None and abs(delta) >= limits.unusual_change:
            flag("Low", key, 2, f"Movement of {delta:+.1f}% (absolute change ≥ {limits.unusual_change:g}%)",
                 "Review the filing for comparability and non-recurring items. The cause is unknown.")

    if book.industrial:
        if trend("debt", 3, rising=True):
            flag("Medium", "debt", 3, "Two consecutive increases in total debt", "Debt service requirements may rise.")
        if ready("Interest coverage", 1) and value("Interest coverage", end) < limits.coverage:
            flag("High", "Interest coverage", 1, f"EBIT / interest below {limits.coverage:g}×",
                 "The earnings buffer for servicing interest is limited.")
        if ready("cfo", 1) and value("cfo", end) < 0:
            flag("High", "cfo", 1, "Operating cash flow below zero", "Operations absorbed cash this period.")
            note(weaknesses, "Operations used cash.", "cfo", n=1)
        if ready("fcf", 2) and max(series("fcf", 2)) < 0:
            flag("Medium", "fcf", 2, "Negative free cash flow in both periods",
                 "Investment spending and operating cash flow together consumed cash.")
        if trend("profit", 2, True) and trend("cfo", 2):
            flag("Medium", "profit", 2, "Profit increased while CFO declined",
                 "Check cash conversion and working-capital movements.", "cfo")
        if trend("Current ratio", 2) and value("Current ratio", end) < limits.current_ratio:
            flag("Medium", "Current ratio", 2, f"Declined and below {limits.current_ratio:g}×",
                 "Current assets may provide limited short-term coverage.")
        for key in ("inventory", "receivables"):
            rate, sales = growth(key), growth("revenue")
            if rate is not None and sales is not None and rate > 0 and rate - sales > limits.growth_gap:
                flag("Medium", key, 2, f"Growth exceeded revenue growth by {rate-sales:.1f} points (above {limits.growth_gap:g})",
                     "More capital may be tied up in the operating cycle.", "revenue")
        if trend("Operating margin", 2) and trend("revenue", 2, True):
            note(weaknesses, "Operating margin fell while revenue rose.", "Operating margin", "revenue")
        if trend("Debt / equity", 2) and trend("Net profit margin", 2, True):
            note(strengths, "Net margin improved as leverage fell.", "Net profit margin", "Debt / equity")
        if ready("profit", 2) and ready("cfo", 2) and all(
            cf < p and p > 0 for cf, p in zip(series("cfo", 2), series("profit", 2))
        ):
            note(attention, "Cash from operations was below common profit in both periods.", "cfo", "profit")
        debt, equity = growth("debt"), growth("equity")
        if debt is not None and equity is not None and debt > max(equity, 0):
            note(attention, "Debt increased faster than equity.", "debt", "equity")

    for check in book.checks:
        if check.date == end and check.status == "Source difference" and check.name == "Balance sheet":
            flags.append(Flag("High", check.name,
                              f"{end.date()} · assets {check.actual/book.scale:,.2f} vs liabilities + equity "
                              f"{check.expected/book.scale:,.2f} {book.unit}",
                              f"Difference exceeds {check.tolerance/book.scale:,.3f} {book.unit}",
                              "Verify period, units and non-controlling interests before relying on this balance sheet."))
    for item in flags:
        if item.severity == "High":
            notes[attention].append(item.trigger + ". " + item.history)
    return sorted(flags, key=lambda f: ("High", "Medium", "Low").index(f.severity)), notes
