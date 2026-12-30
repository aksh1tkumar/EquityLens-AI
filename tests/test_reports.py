"""In-memory report checks using a labelled offline fixture."""

from io import BytesIO
from zipfile import ZipFile

from openpyxl import load_workbook
from pypdf import PdfReader
import pytest

from equitylens.ai.assistant import respond
from equitylens.reports.common import prepare, filename
from equitylens.reports.pdf import pdf
from equitylens.reports.workbook import workbook, SHEETS
from tests.test_financials import sample, NOW
from tests.test_intelligence import record


def test_pdf(record):
    r = prepare(record, generated=NOW, label="Synthetic test")
    pages = PdfReader(BytesIO(pdf(r))).pages
    text = [p.extract_text() for p in pages]
    assert all("TEST.NS" in t and "Developed by Akshit Kumar" in t for t in text)
    assert "₹14.10" in "".join(text)
    assert "2026-12-20" in filename(r, "pdf")


def test_excel(record):
    r = prepare(record)
    r["name"] = '=HYPERLINK("https://example.org")'
    file = BytesIO(workbook(r))
    wb = load_workbook(file)
    assert wb.sheetnames == SHEETS
    assert all(s.max_row >= 5 and s.freeze_panes for s in wb)
    assert wb.calculation.fullCalcOnLoad
    assert wb.active["I2"].data_type == "s"
    assert filename(r, "xlsx") == "TEST_EquityLens_Dashboard.xlsx"
    model = wb["Valuation & Peers"]
    assert model["P14"].value == 0.10
    assert "NPV(" in model["AS20"].value
    assert model["K8"].value == "=V20"
    assert "K8" in wb.active["AI32"].value
    cached = load_workbook(file, data_only=True)
    result = r["model"]["result"]["price"]
    assert cached.worksheets[3]["V20"].value == pytest.approx(result)
    assert cached.active["AI32"].value == pytest.approx(result)
    assert cached.active["S8"].value == pytest.approx(r["annual"]["Revenue"])
    assert len(wb.worksheets[1]._charts) >= 3
    with ZipFile(file) as package:
        assert not any("externalLink" in name for name in package.namelist())
        assert all(b"#REF!" not in package.read(name) for name in package.namelist())


def test_guards_and_freshness(record):
    brief = respond({}, record, "", full=True)
    assert prepare(record, brief)["brief"] is brief
    assert prepare(record | {"id": "changed"}, brief)["brief"] is None
    with pytest.raises(ValueError):
        prepare(record | {"symbol": "OTHER.NS"})
    record["book"].sector = "Bank"
    with pytest.raises(ValueError):
        prepare(record)
    r = prepare(record | {"model": {}})
    wb = load_workbook(BytesIO(workbook(r)))
    assert "DCF unavailable" in wb.worksheets[3]["P12"].value
    assert wb.worksheets[3]["AP1"].value is None
    assert wb.active["AI32"].value == "—"
    assert wb.active["P27"].value == "No complete dated ownership split"


def test_limited_history(record):
    r = prepare(record | {"model": {}})
    r["book"].rows.clear()
    wb = load_workbook(BytesIO(workbook(r)), data_only=True)
    assert wb.active["S8"].value == "—"
    assert wb.worksheets[1]["B13"].value == "Unavailable"


def test_dashboard_periods_and_ownership(record):
    import pandas as pd
    from equitylens.data.market import Snapshot
    from tests.test_financials import INFO

    dates = pd.date_range("2025-01-01", periods=400, tz="Asia/Kolkata")
    daily = pd.DataFrame(
        {"Close": range(1, 401), "Open": 1, "High": 400, "Low": 1, "Volume": 100}, index=dates
    )
    r = prepare(record)
    r["data"] = Snapshot("TEST.NS", NOW, INFO, daily=daily)
    r["benchmark"] = pd.DataFrame(
        {"Stock": [2, 4], "Nifty 50": [2, 3], "Beta": [None, None]}, index=dates[-2:]
    )
    r["ownership"] = {
        "latest": {"promoter": 55, "public": 40, "other": 5, "fpi": 18, "dii": 13},
        "source": "Manual import",
        "date": dates[-1],
    }
    r["peers"] = {sym: {"ROE": 10, "Operating margin": 5, "P/E": 12, "P/B": 1} for sym in ("A.NS", "B.NS")}
    raw = BytesIO(workbook(r))
    wb = load_workbook(raw, data_only=True)
    assert wb.worksheets[2]["B13"].value == "1Y"
    assert wb.worksheets[2].cell(3, 73).value == 1
    assert wb.worksheets[2].cell(3, 74).value == 0.5
    assert wb.worksheets[3]["B40"].value == "A.NS"
    assert sum(wb.active[f"AQ{i}"].value for i in range(2, 5)) == pytest.approx(1)
    assert wb.worksheets[4]["K8"].value == 0.18
    assert "Unverified" in wb.worksheets[4]["B10"].value
    with ZipFile(raw) as z:
        assert b'displayHidden="1"' in z.read("xl/worksheets/sheet1.xml")
        assert not any(n.endswith("vbaProject.bin") for n in z.namelist())
