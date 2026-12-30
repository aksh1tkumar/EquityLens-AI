from datetime import datetime, date
import pytest
from streamlit.testing.v1 import AppTest

from equitylens.analytics.news import interpret, select
from equitylens.data import news, provider
from equitylens.data.market import IST, Snapshot

NOW = datetime(2026, 12, 29, tzinfo=IST)
ITEM = dict(title="Example wins new contract", time=NOW, link="https://example.org/news", publisher="Test", summary="")


@pytest.mark.parametrize("title,tone", [("Profits rise", "Positive"), ("Profit falls", "Negative"),
                                        ("Board meeting", "Neutral"), ("Growth may slow", "Uncertain"),
                                        ("Profit falls as sales rise", "Uncertain")])
def test_tone(title, tone):
    assert interpret(title)["tone"] == tone


def test_selection():
    rows = [ITEM, ITEM | {"title": "different"}, ITEM | {"link": "https://other.test"},
            ITEM | {"title": "Example revenue", "link": "javascript:alert(1)"}]
    assert len(select(rows, "EXAMPLE.NS", "Example Limited", NOW)) == 1
    assert not select(rows, "INFY.NS", "Infosys", NOW)
    assert interpret("Debt rises")["implications"]
    assert not news.yahoo([{}, {"content": None}])


def test_calendar():
    rows = news.events(Snapshot("INFY.NS", NOW), {"Earnings Date": [date(2027, 1, 5)]})
    assert rows[0][2] == "Estimated"


@pytest.mark.parametrize("records", [[], [ITEM | interpret(ITEM["title"])]])
def test_page(monkeypatch, records):
    monkeypatch.setenv("EQUITYLENS_DEMO_ONLY", "0")
    monkeypatch.setattr(provider, "featured", lambda code: ({}, ""))
    monkeypatch.setattr(provider, "snapshot", lambda s: Snapshot(s, NOW))
    monkeypatch.setattr(news, "feed", lambda *a: (records, NOW, ""))
    app = AppTest.from_file("../app.py", default_timeout=30).run()
    app.button(key="nav_newspaper").click().run()
    assert not app.exception
    assert len(app.get("plotly_chart")) == (4 if records else 0)
