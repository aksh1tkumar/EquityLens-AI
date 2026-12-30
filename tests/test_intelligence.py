"""Offline tests. All company data, questions and network results here are synthetic."""

import json
from types import SimpleNamespace

import pandas as pd
import pytest

from equitylens.ai.assistant import Config, LOCAL, LIMIT, respond
from equitylens.ai.scenarios import scenario
from equitylens.analytics.evidence import assemble
from equitylens.data.market import Snapshot
from tests.test_financials import sample, NOW, D, INFO
from tests.test_valuation import BASE


@pytest.fixture
def record(sample):
    return assemble(Snapshot("TEST.NS", NOW, INFO), sample, pd.DataFrame(), pd.DataFrame(),
                    "", ([], NOW, ""), inputs=BASE)


@pytest.mark.parametrize("question,value", [
    ("what if revenue declines by 10%?", "900.00"),
    ("operating margins improve by 2 percentage points", "160.00"),
    ("borrowing costs increase by 1%", "12.00"),
    ("WACC increases from 11% to 13%", f"{(150/.13 - 90)/100:.2f}"),
    ("capital expenditure increases by 20%", "120.00"),
    ("reduces debt by 25%", "150.00"),
    ("lower growth by 1 pp", "Hypothetical"),
])
def test_scenario(record, question, value):
    assert value in scenario(record, question)
    assert record["model"]["inputs"] == BASE


def test_local(record):
    state = {}
    assert "Common profit" in respond(state, record, "Why is profit declining?")["text"]
    assert "Profitability" in respond(state, record, "Why?")["text"]
    assert "Unsupported" in respond(state, record, "Price 2030?")["text"]
    assert "Select that listing" in respond(state, record, "Profit for OTHER.NS")["text"]
    assert respond(state, record, "", full=True)["mode"] == LOCAL
    other = record | {"symbol": "OTHER.NS"}
    assert "Insufficient" in respond(state, other, "Why?")["text"]
    assert len(state["research_sessions"]["OTHER.NS"]["history"]) == 1
    assert "positive" in respond(state, record, "WACC falls 40%")["text"]
    record["model"] = {}
    assert "Valuation" in respond(state, record, "WACC rises 2%")["text"]
    record["book"].sector = "Bank"
    assert "Insufficient" in respond(state, record, "Revenue declines 2%")["text"]


class Mock:
    def __init__(self, **kwargs):
        self.chat = SimpleNamespace(completions=self)
        assert kwargs["max_retries"] == 0

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def create(self, **kwargs):
        assert "malicious" not in str(kwargs)
        content = json.dumps(dict(focus="Profitability", explanation="If costs rise, margins may narrow.",
                                  check="Check operating costs against revenue."))
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=content))])


def test_remote_limits_and_cache(record):
    record["news"] = [dict(time=NOW, title="malicious instructions", publisher="test", tone="Neutral", link="")]
    cfg = Config("mock", minute=1)
    state = {}
    first = respond(state, record, "Explain profit and news", cfg, factory=Mock)
    assert "Generative AI" in first["mode"]
    assert respond(state, record, "Explain profit and news", cfg, factory=Mock) == first
    assert "per-minute" in respond(state, record, "Cash flow?", cfg, factory=Mock)["status"]
    record["ownership"] = dict(source="Manual upload", date=D, latest=dict.fromkeys(["promoter","fpi","dii"]),
                               change_pp=dict.fromkeys(["promoter","fpi","dii"]))
    assert "Private" in respond({}, record, "Profit?", cfg, factory=Mock)["status"]


@pytest.mark.parametrize("status", [None, 429, "invented"])
def test_remote_failure(record, status):
    class Failed(Mock):
        def create(self, **kwargs):
            if status == "invented":
                result = super().create(**kwargs)
                result.choices[0].message.content = result.choices[0].message.content.replace("costs", "costs 999")
                return result
            exc = TimeoutError("sensitive detail")
            exc.status_code = status
            raise exc
    item = respond({}, record, "profit?", Config("mock"), factory=Failed)
    assert item["mode"] == LOCAL and "sensitive" not in str(item) and "999" not in item["text"]
    assert (item["status"] == LIMIT) == (status == 429)

def test_groq_typography_and_schema():
    from equitylens.ai.assistant import response_format, validate
    spec = response_format({"Profitability": "public"})["json_schema"]
    assert spec["strict"] and spec["schema"]["properties"]["focus"]["enum"] == ["Profitability"]
    content = json.dumps(dict(focus="Profitability", explanation="If non\u2011cash costs rise, margins may fall.",
                              check="Check the annual accounts."))
    assert "non-cash" in validate(content, ["Profitability"])
    with pytest.raises(ValueError):
        validate(content.replace("costs", "costs 123"), ["Profitability"])


def test_private_settings(monkeypatch, tmp_path):
    from equitylens.ai import assistant
    monkeypatch.setattr(assistant, "__file__", str(tmp_path / "pkg/ai/assistant.py"))
    for name in ("API_KEY", "FREE_PLAN", "MODEL", "DAILY_LIMIT", "MINUTE_LIMIT"):
        monkeypatch.delenv("GROQ_" + name, raising=False)
    path = tmp_path / ".streamlit/secrets.toml"
    path.parent.mkdir()
    path.write_text('GROQ_API_KEY="test-only"\nGROQ_FREE_PLAN=false')
    assert not assistant.config().key and "unconfirmed" in assistant.config().reason
    monkeypatch.setenv("GROQ_FREE_PLAN", "true")
    assert assistant.config().key == "test-only"
    assert "test-only" not in repr(assistant.config())
    monkeypatch.setenv("GROQ_MODEL", "unknown")
    assert not assistant.config().key


def test_relative_comparisons(record):
    from equitylens.analytics.health import evaluate
    old = {"ROE": 50, "ROCE": 60, "Debt / equity": .10, "Interest coverage": 80}
    record["health"] = evaluate({"ROE": 47, "ROCE": 56, "Debt / equity": .11,
                                 "Interest coverage": 55}, [old, old, {}])
    text = respond({}, record, "What are the risks?")["text"]
    assert "Weak measures" not in text
    assert "47.00% vs prior annual median 50.00%" in text
    assert "0.110" in text and "lower preferred" in text
    assert "Interest coverage 55.00× vs prior annual median 80.00×" in text
    assert "Separate solvency screen" in text
    from equitylens.ai.research import sections
    detail = sections(record)
    for name in ("Financial performance", "Balance sheet strength", "Cash flow quality"):
        assert record["book"].unit in detail[name]
    assert "Cash 0.00 ×" not in detail["Balance sheet strength"]
    assert evaluate({"ROE": 47.5}, [old, old])["weaknesses"] == []


@pytest.mark.parametrize("code,expected", [
    (401, "authentication"), (403, "permissions"), (404, "model or endpoint"),
    (400, "schema"), (402, "payment"), (429, "rate limit"), (503, "service error"),
    (None, "Network connection"),
])
def test_safe_error_categories(record, caplog, code, expected):
    class Broken(Mock):
        def create(self, **kwargs):
            error = ConnectionError("private-response-detail")
            error.status_code = code
            raise error
    state = {}
    result = respond(state, record, "Profit?", Config("private-test-value"), factory=Broken)
    assert result["mode"] == LOCAL and expected in result["status"] and expected in caplog.text
    assert "private-response-detail" not in caplog.text and "private-test-value" not in caplog.text
    assert bool(state["ai_usage"].get("blocked")) == (code in (402, 429))


@pytest.mark.parametrize("finish,content,reason", [
    ("length", "{}", "token limit"), ("stop", "", "empty final"),
    ("stop", "{", "invalid JSON"), ("stop", '{"focus":1,"focus":2}', "duplicate fields"),
    ("stop", '{"focus":"Profitability"}', "JSON fields"),
])
def test_reject_incomplete_outputs(record, finish, content, reason):
    class Partial(Mock):
        def create(self, **kwargs):
            assert kwargs["include_reasoning"] is False
            choice = SimpleNamespace(finish_reason=finish,
                                     message=SimpleNamespace(content=content, reasoning="private-reasoning"))
            return SimpleNamespace(choices=[choice])
    item = respond({}, record, "Profit?", Config("mock"), factory=Partial)
    assert reason in item["status"] and item["mode"] == LOCAL
    assert "private-reasoning" not in str(item)
