"""Quarterly observations, mutually exclusive totals and exact-period differences."""

import pandas as pd

PARTS = ["promoter", "public", "other"]
LABELS = {
    "promoter": "Promoter group", "public": "Public", "other": "Other",
    "fpi": "FII / FPI", "dii": "DII", "mutual_funds": "Mutual funds",
    "insurance": "Insurance", "government": "Public government", "retail": "Retail",
    "pledged": "Pledged (% of promoter)", "shares": "Outstanding shares", "float": "Float shares",
}
COUNTS = ("shares", "float")


def validate_totals(row):
    if abs(sum(row[k] for k in PARTS) - 100) > .0500001:
        raise ValueError("Promoter, public and other must sum to 100% within 0.05 points.")
    for parent, children in [("public", ["fpi", "dii", "government", "retail"]),
                             ("dii", ["mutual_funds", "insurance"])]:
        limit = row.get(parent)
        if pd.isna(limit):
            limit = row["public"] - sum(row.get(k) or 0 for k in ["fpi", "government", "retail"])
        if sum(row.get(k) or 0 for k in children) > limit + .0500001:
            raise ValueError(f"Subcategories exceed the available {parent} holding.")
    if row["promoter"] == 0 and row.get("pledged") is not None:
        raise ValueError("Leave pledged blank when there is no promoter holding.")
    if row.get("shares") is not None and (row.get("float") or 0) > row["shares"]:
        raise ValueError("Float cannot exceed shares outstanding.")


def history(records):
    frame = pd.DataFrame(records).set_index("quarter").sort_index()
    frame.index = pd.DatetimeIndex(frame.index)
    for key in LABELS:
        frame[key] = pd.to_numeric(frame[key]).astype("Int64" if key in COUNTS else float)
    start = frame.index[-1] - pd.offsets.QuarterEnd(7)
    return frame.loc[start:]


def changes(frame, quarters):
    """Missing preceding disclosure stays missing, including gaps within a year."""
    values = frame[list(LABELS)]
    prior = values.reindex(values.index - pd.offsets.QuarterEnd(quarters))
    prior.index = values.index
    return (values - prior).round(6)


def observations(frame):
    for periods, label in [(1, "QoQ"), (4, "YoY")]:
        delta = changes(frame, periods).iloc[-1]
        for key in ("fpi", "dii", "mutual_funds", "pledged"):
            value = delta[key]
            if pd.isna(value) or abs(value) < .005:
                continue
            end = frame.index[-1]
            start = end - pd.offsets.QuarterEnd(periods)
            yield (key, label, start, end, float(value))
