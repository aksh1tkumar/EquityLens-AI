"""Offline Streamlit navigation, demo and fully simulated listing changes."""

from datetime import datetime
from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from equitylens.data import provider
from equitylens.data.directory import STARTERS, search_label
from equitylens.data.market import IST, Snapshot
from equitylens.ui import dashboard as ui

ROOT = Path(__file__).resolve().parents[1]


def test_directory_labels_are_searchable():
    for symbol, name in STARTERS.items():
        assert symbol in search_label(symbol, STARTERS)
        assert name in search_label(symbol, STARTERS)


def test_offline_navigation():
    assert "Market data is disconnected" in ui.preview_chart()
    icons = [icon for icon, _ in ui.MODULES.values()]
    assert len(icons) == len(set(icons))


def test_company_text_is_escaped():
    html = ui.identity("LT.NS", "Larsen & Toubro <script>", None)
    assert "Larsen &amp; Toubro &lt;script&gt;" in html
    assert "Price unavailable" in html
    assert "href" not in ui.profile({"website": "javascript:bad()"})
    assert "&lt;script&gt;" in ui.profile({"longBusinessSummary": "<script>"})


def test_company_and_navigation_persist(monkeypatch):
    def no_requests(*args):
        pytest.fail("Offline demo tried to contact the provider")
    monkeypatch.setattr(provider, "request", no_requests)
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=20)
    app.query_params["demo"] = "1"
    app.run()
    assert not app.exception
    assert app.selectbox(key="company").value is None
    assert app.session_state.active_symbol == "TCS.NS"
    app.selectbox(key="company").select("INFY.NS").run()
    for name, (icon, _) in reversed(ui.MODULES.items()):
        app.button(key=f"nav_{icon}").click().run()
        assert not app.exception
        assert app.session_state["section"] == name
        assert app.selectbox(key="company").value == "INFY.NS"
    assert not {"Generate PDF", "Export to Excel", "Export report"} & {b.label for b in app.button}
    assert len([b for b in app.button if b.label == "Research Reports"]) == 1


def test_locked_company_search_and_clear(monkeypatch):
    monkeypatch.setenv("EQUITYLENS_DEMO_ONLY", "1")
    for method in ("featured", "search", "snapshot"):
        monkeypatch.setattr(provider, method, lambda *_: pytest.fail("Demo contacted provider"))
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=45).run()
    for symbol in ("RELIANCE.NS", "INFY.NS", "HDFCBANK.NS", "SWIGGY.NS", "TCS.NS"):
        app.session_state["report_buffers"] = ("previous",)
        app.selectbox(key="company").select(symbol).run()
        assert not app.exception and app.session_state.active_symbol == symbol
        assert "report_buffers" not in app.session_state
        app.selectbox(key="company").select(None).run()
        assert not app.exception and app.session_state.active_symbol == symbol
        assert symbol in "".join(node.proto.body for node in app.get("html"))


def test_switching_symbols_replaces_every_view(monkeypatch):
    def simulated(symbol):
        index = list(STARTERS).index(symbol)
        base = 100 + index
        bars = pd.DataFrame({"Open": base, "Low": base - 1, "High": base + 1,
                             "Close": [base, base + 1], "Volume": [10, 20]},
                            index=pd.date_range("2025-01-01", periods=2, tz=IST))
        return Snapshot(symbol, datetime(2025, 1, 3, tzinfo=IST),
                        {"longName": "Test " + symbol, "sector": "Sector " + symbol,
                         "trailingPE": base}, bars)
    monkeypatch.setenv("EQUITYLENS_DEMO_ONLY", "0")
    monkeypatch.setattr(provider, "featured", lambda code: ({}, ""))
    monkeypatch.setattr(provider, "snapshot", simulated)
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=20).run()
    assert not app.exception
    prior = "TCS.NS"
    for code in "RELIANCE.NS TCS.NS INFY.NS HDFCBANK.NS ITC.NS SBIN.NS SWIGGY.NS TATATECH.NS RELIANCE.BO".split():
        app.selectbox(key="company").select(code).run()
        assert not app.exception
        html = "".join(node.proto.body for node in app.get("html"))
        assert f"Test {code}" in html and f"Sector {code}" in html
        assert f"Test {prior}" not in html and f"Sector {prior}" not in html
        value = 100 + list(STARTERS).index(code)
        assert f"₹{value + 1}.00" in html and f"{value}.00×" in html
        assert len(app.get("plotly_chart")) == 1
        prior = code
