"""Reconcile independently without editing a source observation."""
from dataclasses import dataclass

from equitylens.analytics.statements import LABELS


@dataclass(frozen=True)
class Check:
    date: object
    name: str
    actual: float | None
    expected: float | None
    tolerance: float
    status: str
    detail: str


def validate(book):
    book.checks.clear()
    for date, row in book.rows.items():
        def check(name, target, keys, formula, *, eps=False, detail=""):
            missing = [LABELS[k] for k in [target, *keys] if k not in row]
            actual = row.get(target)
            expected = None
            if all(k in row for k in keys):
                expected = formula(*(row[k] for k in keys))
            floor = 0.02 if eps else book.scale * 1.5
            tol = max(floor, abs(actual or 0) * (0.001 if eps else 0.0001))
            if missing or expected is None:
                status = "Incomplete"
                detail = "Missing " + ", ".join(missing) if missing else "Invalid share count"
            elif abs(actual - expected) <= tol:
                status = "Within tolerance"
            else:
                status = "Source difference"
                if expected and any(abs(abs(actual / expected) / factor - 1) < .01
                                    for factor in (1e-7, 1e-6, .001, 1000, 1e6, 1e7)):
                    detail = "Possible unit mismatch. Inspect original values."
            book.checks.append(Check(date, name, actual, expected, tol, status, detail))

        check("Balance sheet", "assets", ["liabilities", "group_equity"], lambda l, e: l + e)
        check("Assets subtotal", "assets", ["ca", "nca"], lambda a, b: a + b)
        check("Liabilities subtotal", "liabilities", ["cl", "ncl"], lambda a, b: a + b)
        check("Net movement", "movement", ["cfo", "cfi", "cff"], lambda a, b, c: a + b + c)
        adjustments = [k for k in ["fx", "adjustments"] if k in row]
        check("Closing cash", "closing", ["opening", "movement", *adjustments], lambda *parts: sum(parts),
              detail="Adjustments included only as reported. Check notes for omitted items.")
        check("Basic EPS", "eps", ["profit", "avg_shares"], lambda p, s: p / s if s > 0 else None, eps=True)
        check("After-tax profit", "pat", ["pbt", "tax"], lambda p, t: p - t,
              detail="Inspect discontinued operations and other adjustments.")
        if book.industrial:
            check("Gross profit", "gross", ["operations", "cogs"], lambda r, c: r - c)
            check("Operating profit", "operating", ["gross", "opex"], lambda g, e: g - e)
            check("Free cash flow", "reported_fcf", ["fcf"], lambda x: x)
            if "Calculated" not in book.origins.get((date, "ebitda"), ""):
                check("EBITDA", "ebitda", ["ebit", "da"], lambda e, d: e + d)
    return book.checks
