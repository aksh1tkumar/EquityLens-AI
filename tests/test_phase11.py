"""Phase 11 regression coverage. Synthetic data only."""
from dataclasses import replace
from io import BytesIO

from openpyxl import load_workbook
import pytest
from streamlit.testing.v1 import AppTest

from equitylens.ai.comparison import compare, listings
from equitylens.ai.assistant import respond, Config, LOCAL
from equitylens.data.market import Snapshot
from equitylens.reports.common import prepare
from equitylens.reports.workbook import workbook
from tests.test_financials import sample, NOW, INFO
from tests.test_intelligence import record


@pytest.mark.parametrize("question,expected", [
    ("Compare TCS with Infosys",["TCS.NS","INFY.NS"]),
    ("compare TCS.BO vs INFY.NS",["TCS.BO","INFY.NS"]),
    ("Reliance Industries and TCS",["RELIANCE.NS","TCS.NS"]),
    ("Explain cash flow",[]),
    ("What is the current ratio?", []),
    ("Explain beta and total debt", []),
    ("Analyse 500325.BO", ["RELIANCE.BO"]),
    ("What is the estimated valuation of Asian Paints?", ["ASIANPAINT.NS"]),
    ("Compare Reliance and Adani Enterprises", ["RELIANCE.NS", "ADANIENT.NS"]),
    ("Compare Reliance Infrastructure and Reliance Power", ["RELINFRA.NS", "RPOWER.NS"]),
    ("Explain Swiggy's profitability challenges.", ["SWIGGY.NS"]),
    ("Analyse HDFC Bank's financial stability.", ["HDFCBANK.NS"]),
    ("What are the major risks of Tata Technologies?", ["TATATECH.NS"]),
    ("Explain the recent performance of Suzlon.", ["SUZLON.NS"]),
])
def test_names(question,expected):
    assert listings(question,"TCS.NS")==expected


def test_aligned_comparison(record):
    def load(sym):
        currency="USD" if sym=="INFY.NS" else "INR"
        return (Snapshot(sym,NOW,INFO|{"symbol":sym,"financialCurrency":currency}),
                replace(record["book"],source=replace(record["book"].source,symbol=sym,currency=currency)))
    item=respond({},record,"Compare TCS and Infosys using their financial data",Config("mock"),loader=load)
    assert "No FX" in item["text"] and item["mode"]==LOCAL
    assert "USD million" in item["comparison"][0]["INFY.NS"]
    assert len(item["refs"])==2 and "TEST.NS" not in str(item["refs"])
    assert not compare(["TCS.NS","INFY.NS"],lambda sym:load("TCS.NS"))[1]

    triple = respond({}, record, "Compare the profitability of three IT companies", loader=load)
    assert set(triple["comparison"][0]) == {"Annual measure", "TCS.NS", "INFY.NS", "WIPRO.NS"}
    assert len(triple["refs"]) == 3


def test_other_company_and_follow_up(record):
    state = {}
    def research(sym):
        assert sym == "INFY.NS"
        return record | dict(symbol=sym, id="other", company="Infosys",
                             data=Snapshot(sym, NOW, INFO | {"symbol": sym}),
                             book=replace(record["book"], source=replace(record["book"].source, symbol=sym)))
    for q in ("Analyse Infosys", "Why?"):
        result = respond(state, record, q, Config("mock"), research=research,
                         factory=lambda **kw: pytest.fail("Unexpected external request"))
        assert result["version"] == "other" and "INFY.NS" in result["text"]
        assert result["refs"][0].startswith("INFY.NS") and result["mode"] == LOCAL
    assert state["research_sessions"][record["symbol"]]["summary"] is None
    missing = respond(state, record, "Tell me about Reliance Industries", research=lambda _: record)
    assert "unavailable for RELIANCE.NS" in missing["text"] and not missing["refs"]
    unknown = respond(state, record, "Analyse Zzzzfictional", research=research)
    assert "exact company name" in unknown["text"] and not unknown["refs"]


def test_scenarios_and_risk_order(record):
    reply=respond({},record,"How does a 2 percentage-point increase in WACC affect intrinsic value?")
    assert "Hypothetical" in reply["text"] and "WACC" in reply["text"]
    reply=respond({},record,"Identify the company's three most significant financial risks")
    assert "Risk priorities" in reply["text"] and "Unsupported numeric" not in reply["text"]
    assert "×" not in respond({},record,"Analyse debt and cash position")["text"].split("Cash ")[0].split("Debt ")[1].split(" vs")[0]


def test_workbook_structure(record):
    wb=load_workbook(BytesIO(workbook(prepare(record))))
    assert wb.sheetnames == ["Company Overview","Financial Performance","Market Analysis",
                             "Valuation & Peers","Risk & Insights"]
    assert wb.active == wb.worksheets[0]
    assert wb.worksheets[1]["B13"].value == "FY 2025-03-31"
    assert "MATCH" in wb.active["S8"].value and "ReportYear" in wb.active["S8"].value
    assert len(wb.worksheets[1].data_validations.dataValidation)>0
    assert len(wb.worksheets[3].conditional_formatting)
    for sheet in wb:
        assert sheet.sheet_state=="visible"
        assert sheet["B5"].hyperlink.location=="'Company Overview'!A1"
        assert "$A$1:$AO$44" in sheet.print_area
        assert not sheet.sheet_view.showGridLines and not sheet.sheet_view.showRowColHeaders
        assert sheet.page_setup.orientation=="landscape"
        assert sheet.page_setup.fitToHeight==sheet.page_setup.fitToWidth==1
        assert sheet.sheet_properties.pageSetUpPr.fitToPage
        assert sheet.column_dimensions["AP"].hidden
        assert all(not chart.visible_cells_only for chart in sheet._charts)
        assert len(sheet._images)==5


def test_locked_presentation(monkeypatch):
    monkeypatch.setenv("EQUITYLENS_DEMO_ONLY","1")
    def offline(*args):
        raise AssertionError("Network access attempted")
    monkeypatch.setattr("equitylens.data.provider.snapshot",offline)
    monkeypatch.setattr("equitylens.data.provider.featured",offline)
    app=AppTest.from_file("../app.py",default_timeout=45).run()
    assert not app.exception and app.session_state["demo"]
    assert all(x.label!="Demo mode" for x in app.toggle)
