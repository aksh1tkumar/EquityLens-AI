"""Synthetic disclosure fixtures. No network or user files."""

import io
import json
from datetime import date

import openpyxl
import pandas as pd
import pytest

from equitylens.analytics.ownership import changes, observations
from equitylens.data.disclosures import read_upload, issuer_history, template, TCS

NAME = "Example Limited"
CODE = "EXAMPLE.NS"
ROW = dict(ticker=CODE, company=NAME, source="Test fixture", quarter="2024-03-31",
           promoter=40, public=60, other=0, shares=1000, dii=30, fpi=10, mutual_funds=15)
DATE = date(2025, 6, 30)


def load(rows, deals=False):
    return read_upload(json.dumps(rows).encode(), ".json", CODE, NAME, deals, DATE)


@pytest.mark.parametrize("update", [
    {"ticker": "EXAMPLE.BO"}, {"company": "wrong"}, {"source": ""}, {"promoter": None},
    {"quarter": "2024-04-30"}, {"quarter": "2026-03-31"}, {"other": 1}, {"fpi": 31},
    {"insurance": 18}, {"float": 1001}, {"price": 3}, {"retail": -1}, {"pledged": 101},
    {"shares": 1.25}, {"source": "=formula"}, {"public": "NaN"}, {"dii": True},
])
def test_reject_bad_rows(update):
    with pytest.raises(ValueError):
        load([ROW | update])


def test_period_comparisons_and_duplicates():
    with pytest.raises(ValueError, match="Duplicate"):
        load([ROW, ROW])
    frame = load([ROW, ROW | dict(quarter="2024-06-30", fpi=11, shares=1050),
                  ROW | dict(quarter="2025-03-31", fpi=12, shares=1300)])
    diff = changes(frame, 1)
    assert diff.fpi.iloc[1] == 1 and pd.isna(diff.fpi.iloc[2])
    assert changes(frame, 4).shares.iloc[-1] == 300
    assert list(observations(frame))[0][-1] == 2
    assert frame.pledged.isna().all()


def test_csv_json_and_xlsx():
    csv = template(CODE, NAME, False).decode("utf-8-sig").splitlines()[0]
    values = ",".join(str(ROW.get(k, "")) for k in csv.split(","))
    frame = read_upload((csv + "\n" + values).encode(), ".csv", CODE, NAME)
    pd.testing.assert_frame_equal(load([ROW]), frame)
    book = openpyxl.Workbook()
    book.active.append(list(ROW))
    book.active.append(list(ROW.values()))
    for bad in [False, True]:
        buf = io.BytesIO()
        if bad:
            book.active["C2"] = "=1+1"
        book.save(buf)
        if bad:
            with pytest.raises(ValueError):
                read_upload(buf.getvalue(), ".xlsx", CODE, NAME)
        else:
            pd.testing.assert_frame_equal(read_upload(buf.getvalue(), ".xlsx", CODE, NAME), frame)


def test_duplicate_fields_malformed_and_size():
    for raw, suffix in [(b'[{"ticker":"a","ticker":"b"}]', ".json"), (b"bad", ".xlsx"),
                        (b"a,a\n3,4", ".csv"), (b"0"*1048577, ".csv")]:
        with pytest.raises(ValueError):
            read_upload(raw, suffix, CODE, NAME)


def test_deals_valid_and_unavailable():
    item = dict(ticker=CODE, company=NAME, source="Test", date="2024-06-10", participant="Example",
                type="Block", shares=20, price=110.5)
    assert load([item], True).value_inr.iloc[0] == 2210
    with pytest.raises(ValueError):
        load([item, item], True)
    with pytest.raises(ValueError):
        load([item | dict(participant="")], True)


def test_archive_bound_to_issuer():
    assert issuer_history(CODE, TCS).empty
    assert issuer_history("TCS.NS", NAME).empty
    frame = issuer_history("TCS.NS", TCS)
    from pathlib import Path
    archive = Path(__file__).parents[1] / "equitylens/data/filings/tcs.csv"
    if not archive.is_file():
        assert frame.empty
        return
    assert len(frame) == 7
    assert (frame[["promoter", "public", "other"]].sum(axis=1) - 100).abs().lt(.05).all()
    assert frame.source.str.startswith("https://www.tcs.com/").all()
