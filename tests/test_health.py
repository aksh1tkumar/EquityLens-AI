"""Independent scoring examples, missing data and evidence isolation."""

from datetime import datetime

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from equitylens.analytics.health import GROUPS, LOW, evaluate, assess, risks
from equitylens.analytics.summary import build
from equitylens.data import provider, news
from equitylens.data.market import IST, Snapshot
from tests.test_financials import sample, D, NOW


def test_hand_calculated_score():
    old = {k: 10.0 for keys in GROUPS.values() for k in keys}
    current = {k: 8 if k in LOW else 12 for k in old}
    score = evaluate(current, [old]*3)
    assert score["total"] == 100 and score["label"] == "Strong"
    # Four equally weighted metrics per category. One lost and one half credit.
    current.update({"ROE": 2, "Net profit margin": 10})
    score = evaluate(current, [old]*3)
    assert score["scores"]["Profitability"] == 12.5
    assert score["total"] == 92.5
    assert "ROE" in score["weaknesses"]
    assert evaluate(current, [old]*3, industrial=False)["total"] is None
    assert evaluate({}, [old]*3)["total"] is None
    for key in GROUPS["Valuation"]:
        current.pop(key)
    score = evaluate(current, [old]*3)
    assert score["total"] is None and score["scores"]["Valuation"] is None


def test_evidence_and_scope(sample):
    assert assess(sample)["total"] is None
    sample.rows[D]["equity"] = -1
    result = risks(sample, pd.DataFrame(), pd.DataFrame(), "", [], NOW)
    assert len(result) == 13 and result[1]["Level"] == "High"
    assert result[-1]["Level"] == "Insufficient information"
    with pytest.raises(ValueError):
        build(Snapshot("OTHER.NS", NOW), sample, pd.DataFrame(), pd.DataFrame(), "", ([], NOW, ""))


def test_local_navigation_without_data(monkeypatch):
    monkeypatch.setenv("EQUITYLENS_DEMO_ONLY", "0")
    monkeypatch.setattr(provider, "featured", lambda code: ({}, ""))
    monkeypatch.setattr(provider, "snapshot", lambda s: Snapshot(s, NOW))
    monkeypatch.setattr(news, "feed", lambda *a: ([], NOW, "Offline"))
    monkeypatch.setattr(provider, "request", lambda *a: pytest.fail("unexpected network"))
    app = AppTest.from_file("../app.py", default_timeout=30).run()
    for icon in ("calculate", "account_tree", "monitor_heart", "shield", "summarize"):
        app.button(key="nav_" + icon).click().run()
        assert not app.exception
