"""Hand-worked synthetic examples. No external market requests."""
from datetime import datetime

import pandas as pd
import pytest

from equitylens.analytics.growth import change, growth
from equitylens.analytics.ratios import NM, divide, ratios
from equitylens.analytics.review import review, Thresholds
from equitylens.analytics.statements import Book, normalize, sector
from equitylens.analytics.validation import validate
from equitylens.data.market import IST, Snapshot
from equitylens.data.statements import Statements, _fetch, fetch
from equitylens.ui.financial_charts import CHARTS, figure

D = pd.Timestamp("2025-03-31")
P = pd.Timestamp("2024-03-31")
NOW = datetime(2026, 12, 20, tzinfo=IST)
INFO = dict(symbol="TEST.NS", currency="INR", financialCurrency="INR", sector="Technology",
            quoteType="EQUITY", exchange="NSI")


def source(frames=None, freq="yearly"):
    return Statements("TEST.NS", freq, "INR", NOW, frames or {})


@pytest.fixture
def sample():
    # Example in whole rupees. Opening capital employed 600, closing 800.
    return Book(source(), "Non-financial", {
        P: dict(equity=400, assets=800, cl=200, cash=50, debt=150,
                inventory=60, receivables=80, payables=30, revenue=800, profit=80),
        D: dict(equity=600, common=600, assets=1000, liabilities=400, group_equity=600,
                ca=400, cl=200, nca=600, ncl=200, cash=100, debt=200, inventory=100,
                receivables=120, payables=70, price=15, avg_shares=100, shares=100,
                revenue=1000, profit=100, eps=1, dps=.2, pat=120, pbt=150, tax=30, ebit=160,
                gross=400, ebitda=200, operating=140, interest=10, cogs=600,
                cfo=180, capex=-50, fcf=130, reported_fcf=130, cfi=-50, cff=-90,
                opening=58, movement=40, fx=2, closing=100)
    })


def test_all_ratios_against_hand_worked_example(sample):
    actual = ratios(sample, D)
    expected = {
        "Gross margin":40, "Operating margin":14, "EBITDA margin":20, "Net profit margin":10,
        "ROE":20, "ROA":13.333333, "ROCE":22.857143, "ROIC":21.333333,
        "Working capital":200, "Cash ratio":.5, "Current ratio":2, "Quick ratio":1.5,
        "Interest coverage":16, "Equity ratio":60, "Debt / equity":.3333333, "Debt / assets":20,
        "Net debt":100, "Net debt / EBITDA":.5, "Asset turnover":1.111111,
        "Inventory turnover":7.5, "Receivables turnover":10, "Payables turnover":12,
        "DIO":48.666667, "DSO":36.5, "DPO":30.416667, "Cash conversion cycle":54.75,
        "Operating cash margin":18, "Free cash margin":13, "Free cash flow":130, "CFO / net income":1.8,
        "Cash flow / debt":102.857143, "Capex / revenue":5,
        "P/E":15, "P/B":2.5, "P/S":1.5, "EV / EBITDA":8, "EV / revenue":1.6,
        "Earnings yield":6.666667, "Dividend payout":20, "Dividend yield":1.333333,
        "Book value per share":6, "EPS":1,
    }
    assert {key: val.value for key, val in actual.items()} == pytest.approx(expected)


def test_unavailable_and_negative(sample):
    assert divide(1, 0) == NM and divide(1, None) is None
    sample.rows[D].update(equity=-40, profit=-20, ebitda=-10, eps=-.2, interest=0)
    r = ratios(sample, D)
    for key in ("ROE", "P/E", "Debt / equity", "Net debt / EBITDA", "EV / EBITDA", "Interest coverage"):
        assert r[key].value == NM
    assert r["Net profit margin"].value == -2
    assert ratios(sample, P)["ROE"].value is None


def test_cagr_endpoints(sample):
    for n in [3, 5, 10]:
        sample.rows[D - pd.DateOffset(years=n)] = {"revenue":1000 / 1.1**n}
        assert growth(sample, D)[f"{n}Y CAGR"]["revenue"] == pytest.approx(10)
    assert change(-2, 1, "profit") == "Loss → profit"
    assert change(2, -1, "eps", 5) == "Profit → loss"
    assert change(0, 8, "profit", 3) == NM
    assert change(-5, -1, "cfo") == NM
    assert change(5, 0, "revenue", 3) == NM


def test_quarters_have_exact_dates_and_no_annualised_multiples(sample):
    sample.source.frequency = "quarterly"
    assert growth(sample,D)["QoQ"]["revenue"] is None
    assert growth(sample,D)["Quarterly YoY"]["revenue"] == 25
    assert ratios(sample,D)["ROE"].value is None
    assert "P/E" not in ratios(sample,D)
    sample.rows[pd.Timestamp("2024-12-31")] = {"equity":400, "revenue":500}
    assert growth(sample,D)["QoQ"]["revenue"] == 100
    assert ratios(sample,D)["ROE"].value == 20


def test_no_duplicate_or_fabricated_cells():
    frame = pd.DataFrame([[120, 121], [10,10], [2,2], [None,None]], columns=[D,D],
                         index=["Total Revenue", "EBIT", "Depreciation And Amortisation", "BasicEPS"])
    book = normalize(source({"Income":frame}), INFO)
    assert book.dates == [D] and book.rows[D] == {"ebit":10,"da":2,"ebitda":12}
    assert "Calculated" in book.origins[D,"ebitda"]
    assert "conflicting" in str(book.issues) and "duplicate" in str(book.issues)
    assert book.source.frames["Income"].iloc[0,1] == 121


@pytest.mark.parametrize("tag,value", [("frequency","trailing"), ("symbol","OTHER.NS"),
                                       ("currency","USD"), ("unit","millions")])
def test_reject_mixed_units_ticker_period(tag,value):
    f = pd.DataFrame({D:[100]}, index=["TotalAssets"])
    f.attrs[tag]=value
    assert not normalize(source({"Balance":f}), INFO).rows


def test_unscaled_facts_and_split_guard():
    f = pd.DataFrame({D:[1.5e7, 1.27]}, index=["TotalRevenue","Basic EPS"])
    f.attrs["basis"]="Consolidated"
    bars = pd.DataFrame({"Close":[9,11], "Stock Splits":[0,2]}, index=[D,D+pd.Timedelta(days=1)])
    b=normalize(source({"Income":f}),INFO,bars)
    assert b.basis=="Consolidated" and b.rows[D]["revenue"]/b.scale==1.5
    assert b.rows[D]["eps"]==1.27 and "price" not in b.rows[D]
    bars["Stock Splits"]=0
    assert normalize(source({"Income":f}),INFO,bars).rows[D]["price"]==9


def test_validation_and_rounding(sample):
    sample.rows[D] = {k: v*1e7 if k not in ("eps","dps","price") else v for k,v in sample.rows[D].items()}
    first = [c for c in validate(sample) if c.date == D]
    assert not any(c.status == "Source difference" for c in first)
    sample.rows[D].update(assets=5e9, closing=101e7, eps=10)
    diff = [c.name for c in validate(sample) if c.status == "Source difference"]
    assert set(diff)=={"Balance sheet","Basic EPS","Assets subtotal"}
    sample.rows[D]["closing"] = 140e7
    assert any(c.name=="Closing cash" and c.status=="Source difference" for c in validate(sample))
    assert sample.rows[D]["assets"] == 5e9


@pytest.mark.parametrize("industry,expected", [("Banks - Regional","Bank"),("Credit Services","NBFC / credit"),
                                              ("Insurance - Life","Insurance")])
def test_financial_sector_exclusions(sample,industry,expected):
    sample.sector=sector({"industry":industry})
    assert sample.sector == expected
    sample.rows[D].update(loans=700, deposits=1000, cfo=-100, fcf=-400, debt=10000)
    r={d:ratios(sample,d) for d in sample.dates}
    assert not {"ROCE","Quick ratio","Debt / equity","Interest coverage"}.intersection(r[D])
    if expected != "Insurance":
        assert r[D]["Gross NPA"].value is None
    else:
        assert "Gross NPA" not in r[D]
    if expected=="Bank":
        assert r[D]["Credit / deposits"].value==70
    flags,_=review(sample,r,D)
    assert "Operating cash flow" not in [f.metric for f in flags]


def test_evidence_and_thresholds(sample):
    sample.rows[D].update(cfo=-5, fcf=-15, shares=120, interest=200, debt=2000, equity=-10)
    sample.rows[P].update(fcf=-5, shares=100, cfo=10)
    sample.rows[pd.Timestamp("2023-03-31")]={"debt":10}
    r={d:ratios(sample,d) for d in sample.dates}
    flags,notes=review(sample,r,D)
    assert {f.severity for f in flags}=={"High","Medium","Low"}
    assert all(f.implication and f.trigger and "2025" in f.history for f in flags)
    assert {"Interest coverage","Operating cash flow","Total debt","Calculated free cash flow"}.issubset({f.metric for f in flags})
    custom,_=review(sample,r,D,Thresholds(coverage=.1))
    assert "Interest coverage" not in [f.metric for f in custom]
    assert notes["Financial weaknesses"]


def test_charts(sample):
    r={d:ratios(sample,d) for d in sample.dates}
    g={d:growth(sample,d) for d in sample.dates}
    for name in CHARTS:
        fig=figure(sample,sample.dates,r,g,name)
        assert fig.data and fig.layout.yaxis.title.text
        assert fig.data[0].hovertemplate
        fig.to_json()


def test_provider_cache_and_failure(monkeypatch):
    from equitylens.data import provider
    calls=[]
    class Fake:
        def __init__(self, symbol):
            self.symbol=symbol
        def get_income_stmt(self, freq, pretty):
            calls.append((self.symbol,freq))
            return pd.DataFrame({D:[50]},index=["Revenue"])
        get_balance_sheet=get_income_stmt
        def get_cash_flow(self, **kwargs):
            raise TimeoutError()
    monkeypatch.setattr(provider.yf, "Ticker", Fake)
    _fetch.clear()
    try:
        snap=Snapshot("TEST.NS", NOW, INFO)
        assert fetch(snap,"yearly").errors
        assert len(fetch(snap,"yearly").frames)==2 and len(calls)==2
        assert len(fetch(snap,"quarterly").frames)==2 and len(calls)==4
        assert not fetch(Snapshot("INVALID",NOW,INFO),"yearly").frames
        assert not fetch(Snapshot("OTHER.NS",NOW,INFO),"yearly").frames
    finally:
        _fetch.clear()
