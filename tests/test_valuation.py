"""Independent flat perpetuity, operating investment and multiple examples."""

import pytest
from equitylens.analytics.valuation import dcf, cost_of_capital, eligibility, sensitivity
from equitylens.analytics.peers import comparison, implied, metrics, comparable
from tests.test_financials import sample, D

BASE = dict(revenue=1000, opening_wc=100, growth=0, margin=20, tax=20, da=5, capex=6, wc=10,
            wacc=10, terminal=0, cash=100, assets=20, debt=200, claims=10, shares=100)


def test_flat_perpetuity():
    result = dcf(**BASE)
    assert result["forecast"].FCFF.tolist() == [150]*5
    assert result["pv"] == pytest.approx(568.6180154)
    assert result["terminal"] == 1500
    assert result["enterprise"] == pytest.approx(1500)
    assert result["equity"] == pytest.approx(1410)
    assert result["price"] == pytest.approx(14.1)
    assert dcf(**(BASE | {"growth": 10}))["forecast"].FCFF.iloc[0] == pytest.approx(155)
    assert sensitivity(BASE).loc[10, 0] == pytest.approx(14.1)
    assert sensitivity(BASE | {"terminal": 9}).isna().any().any()


def test_cost():
    result = cost_of_capital(6, 1.2, 5, 8, 25, 600, 400)
    assert result["Cost of equity"] == 12 and result["WACC"] == pytest.approx(9.6)
    with pytest.raises(ValueError):
        cost_of_capital(6, 1, 4, 5, 25, 0, 0)


@pytest.mark.parametrize("bad", [dict(wacc=3, terminal=4), dict(terminal=10), dict(wacc=None),
                       dict(shares=0), dict(tax=120), dict(claims=2000), dict(capex=40),
                       dict(margin=float("nan")), dict(growth=-100)])
def test_invalid(bad):
    with pytest.raises(ValueError):
        dcf(**(BASE | bad))


def test_peers_and_eligibility(sample):
    assert eligibility(sample) == ""
    target = metrics(sample, D)
    assert target["P/E"] == 15
    values = comparison(sample.rows[D], target, [{"P/E": 10}, {"P/E": 14}, {"P/E": -2}])
    assert values[0]["Median"] == values[0]["Implied ₹"] == 12
    assert values[0]["Premium %"] == 25
    assert implied("EV / EBITDA", 8, sample.rows[D]) == 15
    assert comparable(sample, sample, D, "IT", "IT")
    sample.rows[D]["fcf"] = -1
    assert eligibility(sample)
    sample.rows[D]["equity"] = -1
    sample.rows[D]["profit"] = -1
    assert metrics(sample, D)["P/E"] is None and metrics(sample, D)["P/B"] is None
    sample.sector = "Bank"
    assert "unsuitable" in eligibility(sample)
