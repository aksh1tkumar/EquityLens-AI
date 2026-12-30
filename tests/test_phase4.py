from datetime import datetime
from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from equitylens.data import provider
from equitylens.data.market import Snapshot, IST
from equitylens.analytics.technical import indicators, market_observations


@pytest.mark.parametrize("size", [0, 1, 12])
def test_pages_without_benchmark(monkeypatch, size):
    def snapshot(symbol):
        frame = pd.DataFrame(dict(Open=100, High=102, Low=97, Close=101, Volume=20),
                             index=pd.bdate_range("2024-01-01", periods=size, tz=IST))
        return Snapshot(symbol, datetime(2024, 3, 1, tzinfo=IST), daily=frame)
    monkeypatch.setenv("EQUITYLENS_DEMO_ONLY", "0")
    monkeypatch.setattr(provider, "featured", lambda code: ({}, ""))
    monkeypatch.setattr(provider, "snapshot", snapshot)
    monkeypatch.setattr(provider, "benchmark", lambda: (pd.DataFrame(), "Index offline"))
    app = AppTest.from_file(str(Path(__file__).parents[1]/"app.py"), default_timeout=30).run()
    app.selectbox(key="company").select("INFY.NS").run()
    app.button(key="nav_candlestick_chart").click().run()
    assert not app.exception
    if size:
        assert "Insufficient data" in "".join(x.proto.body for x in app.get("html"))
    app.button(key="nav_group").click().run()
    assert not app.exception
    assert "Quarterly filing unavailable" in "".join(x.proto.body for x in app.get("html"))


def test_pressure_and_incomplete_52_week_coverage():
    frame = pd.DataFrame(dict(Open=10., High=11., Low=9., Close=10., Volume=1.),
                         index=pd.bdate_range("2023-01-01", periods=280))
    frame.iloc[-1, [3, 4]] = [11., 100.]
    last = indicators(frame).iloc[-1]
    assert last.Pressure == pytest.approx(100/119)
    assert market_observations(last)["pressure"] == "Buying"
    assert market_observations(last)["volume_spike"]
    frame.loc[frame.index[-2], "High"] = float("nan")
    last = indicators(frame).iloc[-1]
    assert pd.isna(last["52W high"]) and "pressure" not in market_observations(last)
