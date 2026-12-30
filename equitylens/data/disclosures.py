"""Local reviewed issuer records and strictly bounded, session-only upload parsing."""

import csv
import io
import json
import re
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from zipfile import ZipFile

from defusedxml import ElementTree
import openpyxl
import pandas as pd
import streamlit as st

from equitylens.analytics.ownership import COUNTS, LABELS, PARTS, history, validate_totals
from equitylens.data.market import IST

IDENTITY = ["ticker", "company"]
HOLDINGS = IDENTITY + ["quarter", "source", *LABELS]
DEALS = IDENTITY + ["date", "source", "participant", "type", "shares", "price"]
TYPES = ("Bulk", "Block", "Insider", "Promoter")
LIMIT = 1024 * 1024
TCS = "Tata Consultancy Services Limited"


def normal(value):
    return " ".join(value.casefold().split())


@st.cache_data(max_entries=32, ttl=3600, show_spinner=False)
def issuer_history(symbol, name):
    if symbol not in ("TCS.NS", "TCS.BO") or normal(name) not in {normal(TCS), "tata consultancy services"}:
        return pd.DataFrame()
    rows = []
    archive = Path(__file__).parent / "filings" / "tcs.csv"
    if not archive.is_file():
        return pd.DataFrame()
    with archive.open(encoding="utf-8") as file:
        for record in csv.DictReader(file):
            total = int(record["shares"])
            row = dict(ticker=symbol, company=TCS, quarter=record["quarter"], source=record["source"],
                       shares=total, float=None, fpi=100 * (int(record["fpi_i"]) + int(record["fpi_ii"])) / total)
            for key in ("promoter", "public", "government"):
                row[key] = 100 * int(record[key + "_shares"]) / total
            for key in ("other", "dii", "mutual_funds", "insurance", "retail", "pledged"):
                row[key] = float(record[key])
            validate_totals(row)
            if date.fromisoformat(row["quarter"]) <= datetime.now(IST).date():
                rows.append(row)
    return history(rows) if rows else pd.DataFrame()


def template(symbol, company, deals):
    buf = io.StringIO()
    writer = csv.writer(buf)
    fields = DEALS if deals else HOLDINGS
    writer.writerow(fields)
    safe = [("'" + s if s.lstrip().startswith(("=", "+", "-", "@")) else s) for s in (symbol, company)]
    writer.writerow(safe + [""] * (len(fields) - 2))
    return buf.getvalue().encode("utf-8-sig")


def excel(raw):
    with ZipFile(io.BytesIO(raw)) as archive:
        entries = archive.infolist()
        if len(entries) > 64 or sum(e.file_size for e in entries) > 4 * LIMIT:
            raise ValueError
        for entry in entries:
            if not entry.filename.lower().endswith((".xml", ".rels")):
                raise ValueError
            for _, item in ElementTree.iterparse(io.BytesIO(archive.read(entry)), forbid_dtd=True):
                if item.attrib.get("TargetMode") == "External" or item.tag.endswith("}f"):
                    raise ValueError
                if item.tag.endswith("}c") and not re.fullmatch("[A-T][1-9][0-9]{0,2}", item.get("r", "")):
                    raise ValueError
                item.clear()
    book = openpyxl.load_workbook(io.BytesIO(raw), read_only=True, keep_links=False)
    try:
        if len(book.sheetnames) != 1:
            raise ValueError
        sheet = book.worksheets[0]
        sheet.reset_dimensions()
        for cells in sheet.iter_rows(max_col=20, max_row=999):
            row = []
            for cell in cells:
                if cell.data_type in ("f", "e") or "%" in (cell.number_format or ""):
                    raise ValueError
                row.append(cell.value)
            while row and row[-1] is None:
                row.pop()
            if row:
                yield row
    finally:
        book.close()


def unique_object(pairs):
    data = dict(pairs)
    if len(pairs) != len(data):
        raise ValueError
    return data


def parse(raw, suffix):
    if suffix == ".json":
        records = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique_object)
        if not isinstance(records, list) or not all(isinstance(item, dict) for item in records):
            raise ValueError
        return records
    if suffix == ".csv":
        rows = csv.reader(io.StringIO(raw.decode("utf-8-sig")), strict=True)
    elif suffix == ".xlsx":
        rows = excel(raw)
    else:
        raise ValueError
    fields = next(rows)
    if len(fields) != len(set(fields)) or len(fields) > 20:
        raise ValueError
    records = []
    for values in rows:
        if not values:
            continue
        if len(records) >= 500 or len(values) > len(fields):
            raise ValueError
        records.append(dict(zip(fields, values + [None] * (len(fields) - len(values)))))
    return records


def plain(value):
    if isinstance(value, datetime):
        return value.date().isoformat()
    if value is None:
        return ""
    if isinstance(value, (bool, dict, list)):
        raise ValueError("Use only plain text, dates and numbers.")
    value = str(value).strip()
    if len(value) > 500 or not value.isprintable() or value.startswith(("=", "+", "-", "@", "'")):
        raise ValueError("Remove formulas, control characters, negatives or oversized fields.")
    return value


def numeric(text, key):
    if key in COUNTS:
        if not re.fullmatch(r"\d{1,15}", text) or (key == "shares" and not int(text)):
            raise ValueError("Use whole share counts and positive outstanding or transaction shares.")
        return int(text)
    if not re.fullmatch(r"\d{1,9}(?:\.\d{1,10})?", text):
        raise ValueError(f"Invalid {key}. Use plain decimal numbers.")
    value = float(text)
    if (key == "price" and value <= 0) or (key != "price" and value > 100):
        raise ValueError("Use percentages from 0 to 100 and positive INR prices.")
    return value


def validate(record, symbol, company, deals, today):
    required = DEALS if deals else IDENTITY + ["quarter", "source", *PARTS]
    fields = DEALS if deals else HOLDINGS
    if set(record) - set(fields):
        raise ValueError("Unrecognised column. Use the template headings.")
    row = {key: plain(record.get(key)) for key in fields}
    if any(not row[k] for k in required):
        raise ValueError("Missing required values. Check the template and source.")
    if row["ticker"].upper() != symbol or normal(row["company"]) != normal(company):
        raise ValueError("Company or exchange ticker differs from this listing.")
    row["ticker"], row["company"] = symbol, company
    key = "date" if deals else "quarter"
    try:
        end = date.fromisoformat(row[key])
    except ValueError:
        raise ValueError("Use YYYY-MM-DD dates.") from None
    if end.isoformat() != row[key] or end > today or end.year < 1900:
        raise ValueError("Use a valid non-future date in YYYY-MM-DD format.")
    if not deals and not pd.Timestamp(end).is_quarter_end:
        raise ValueError("Use a calendar quarter end.")
    for column in (("shares", "price") if deals else LABELS):
        row[column] = numeric(row[column], column) if row[column] else None
    if deals:
        if row["type"] not in TYPES:
            raise ValueError("Type must be Bulk, Block, Insider or Promoter.")
        row["value_inr"] = float(round(row["shares"] * Decimal(str(row["price"])), 2))
    else:
        validate_totals(row)
    return row


def read_upload(raw, suffix, symbol, company, deals=False, today=None):
    if not 0 < len(raw) <= LIMIT:
        raise ValueError("Supply a non-empty file up to 1 MiB.")
    try:
        records = parse(raw, suffix.lower())
    except Exception:
        raise ValueError("Unreadable or unsafe file. Use plain CSV, JSON or one values-only XLSX sheet.") from None
    if not 1 <= len(records) <= (500 if deals else 8):
        raise ValueError("Supply 1–8 quarterly rows or 1–500 transactions.")
    today = today or datetime.now(IST).date()
    rows, seen = [], set()
    for i, record in enumerate(records, 1):
        try:
            row = validate(record, symbol, company, deals, today)
            key = (row["date"], normal(row["participant"]), row["type"], row["shares"], row["price"]) if deals else row["quarter"]
            if key in seen:
                raise ValueError("Duplicate disclosure.")
        except ValueError as exc:
            raise ValueError(f"Record {i} · {exc}") from None
        rows.append(row)
        seen.add(key)
    if deals:
        return pd.DataFrame(rows).sort_values("date", ascending=False)
    frame = history(rows)
    if len(frame) != len(rows):
        raise ValueError("Keep all rows within eight consecutive calendar quarters.")
    return frame
