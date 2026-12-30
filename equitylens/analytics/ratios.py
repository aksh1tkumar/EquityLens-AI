"""Deterministic ratios, with machine-readable missing and not-meaningful states."""

from dataclasses import dataclass

from equitylens.analytics.statements import previous

NM = "Not meaningful"


@dataclass(frozen=True)
class Result:
    value: float | str | None
    unit: str
    group: str
    formula: str


def divide(num, den, *, percent=False):
    if num is None or den is None:
        return None
    if den <= 0:
        return NM
    return num / den * (100 if percent else 1)


def ratios(book, date):
    annual = book.annual
    start = previous(date, 12 if annual else 3)
    days = (date - start).days
    current, opening = book.rows[date], book.rows.get(start, {})
    get = current.get
    output = {}

    def put(name, value, unit, formula):
        output[name] = Result(value, unit, group, formula)

    def ratio(name, num, den, formula, unit="×", *, invalid=False):
        value = divide(num, den, percent=unit == "%")
        put(name, NM if invalid and value is not None else value, unit, formula)

    def average(key):
        a, b = opening.get(key), get(key)
        if a is None or b is None:
            return None
        return (a + b) / 2 if min(a, b) >= 0 else -1

    def capital(row, invested):
        keys = ("debt", "equity", "cash") if invested else ("assets", "cl")
        if not all(k in row for k in keys):
            return None
        if invested:
            return row["debt"] + row["equity"] - row["cash"]
        return row["assets"] - row["cl"]

    def avg_capital(invested):
        pair = [capital(r, invested) for r in (opening, current)]
        if None in pair:
            return None
        return sum(pair) / 2 if min(pair) > 0 else -1

    rev, profit, debt, equity = map(get, ("revenue", "profit", "debt", "equity"))
    industrial = book.industrial
    group = "Profitability"
    if industrial:
        for name, key, numerator in [("Gross margin", "gross", "Gross profit"),
                                     ("EBITDA margin", "ebitda", "EBITDA"),
                                     ("Operating margin", "operating", "Operating profit"),
                                     ("Net profit margin", "profit", "Common profit")]:
            ratio(name, get(key), rev, numerator + " ÷ total revenue", "%")
    ratio("ROE", profit, average("equity"), "Common profit ÷ average shareholders’ equity", "%",
          invalid=equity == 0 or opening.get("equity") == 0)
    ratio("ROA", get("pat"), average("assets"), "PAT including NCI ÷ average assets", "%")
    if industrial:
        ratio("ROCE", get("ebit"), avg_capital(False), "EBIT ÷ average (assets − current liabilities)", "%")
        tax_rate = divide(get("tax"), get("pbt"))
        usable = isinstance(tax_rate, float) and 0 <= tax_rate <= 1
        nopat = get("ebit") * (1 - tax_rate) if usable and "ebit" in current else None
        ratio("ROIC", nopat, avg_capital(True),
              "EBIT × (1 − tax expense ÷ PBT) ÷ average (debt + equity − cash)", "%")
        if not usable and tax_rate is not None:
            put("ROIC", NM, "%", output["ROIC"].formula)

        group = "Liquidity"
        ca, cl, cash = get("ca"), get("cl"), get("cash")
        quick = ca - get("inventory") if ca is not None and "inventory" in current else None
        ratio("Current ratio", ca, cl, "Current assets ÷ current liabilities")
        ratio("Quick ratio", quick, cl, "(Current assets − inventory) ÷ current liabilities")
        ratio("Cash ratio", cash, cl, "Cash and equivalents ÷ current liabilities")
        put("Working capital", ca - cl if ca is not None and cl is not None else None,
            book.unit, "Current assets − current liabilities")

        group = "Solvency"
        ratio("Debt / equity", debt, equity, "Total debt ÷ shareholders’ equity")
        ratio("Debt / assets", debt, get("assets"), "Total debt ÷ assets", "%")
        ratio("Interest coverage", get("ebit"), get("interest"), "EBIT ÷ interest expense")
        net = debt - cash if debt is not None and cash is not None else None
        put("Net debt", net, book.unit, "Debt − cash and equivalents")
        ratio("Net debt / EBITDA", net, get("ebitda") if annual else None, "Net debt ÷ annual EBITDA")
        ratio("Equity ratio", equity, get("assets"), "Shareholders’ equity ÷ assets", "%")

        group = "Efficiency"
        ratio("Asset turnover", rev, average("assets"), "Revenue ÷ average assets")
        for title, key, short, flow, label in [
            ("Inventory", "inventory", "DIO", get("cogs"), "COGS"),
            ("Receivables", "receivables", "DSO", rev, "Revenue"),
            ("Payables", "payables", "DPO", get("cogs"), "COGS"),
        ]:
            base = average(key)
            ratio(title + " turnover", flow, base, f"{label} ÷ average {key}",
                  invalid=flow is not None and flow < 0)
            ratio(short, base * days if base is not None else None, flow,
                  f"Average {key} × days in period ÷ {label}", "days", invalid=base == -1)
        dso, dio, dpo = [output[k].value for k in ("DSO", "DIO", "DPO")]
        cycle = None
        if None not in (dso, dio, dpo):
            cycle = NM if NM in (dso, dio, dpo) else dso + dio - dpo
        put("Cash conversion cycle", cycle, "days", "DSO + DIO − DPO")

        group = "Cash flow"
        put("Free cash flow", get("fcf"), book.unit, "CFO + signed capital expenditure")
        ratio("Operating cash margin", get("cfo"), rev, "CFO ÷ revenue", "%")
        ratio("Free cash margin", get("fcf"), rev, "Free cash flow ÷ revenue", "%")
        ratio("CFO / net income", get("cfo"), profit, "CFO ÷ common profit")
        ratio("Cash flow / debt", get("cfo"), average("debt"), "CFO ÷ average total debt", "%")
        capex = get("capex")
        ratio("Capex / revenue", -capex if capex is not None and capex <= 0 else None,
              rev, "Negative of signed capex ÷ revenue", "%")
    elif book.sector in ("Bank", "NBFC / credit"):
        group = "Sector disclosures"
        put("Net interest income", get("nii"), book.unit, "Reported net interest income")
        for key, title in [("nim", "Net interest margin"), ("gnpa", "Gross NPA"),
                           ("nnpa", "Net NPA"), ("car", "Capital adequacy"),
                           ("cost_income", "Cost to income")]:
            put(title, get(key), "%", "Only explicitly reported percentages are accepted")
        if book.sector == "Bank":
            ratio("Credit / deposits", get("loans"), get("deposits"), "Gross advances ÷ total deposits", "%")

    group = "Valuation and per-share"
    price, shares, eps = get("price"), get("shares"), get("eps")
    cap = price * shares if price and shares and shares > 0 else None
    ev = cap + net if industrial and cap is not None and net is not None else None
    currency = book.source.currency
    ratio("Book value per share", get("common"), shares, "Common book equity ÷ closing ordinary shares", currency)
    put("EPS", eps, currency, "Reported basic EPS")
    ratio("P/B", cap, get("common"), "Period-end market capitalisation ÷ common book equity")
    if annual:
        ratio("P/E", price, eps, "Period-end close ÷ annual basic EPS")
        if industrial:
            ratio("P/S", cap, rev, "Period-end market capitalisation ÷ annual revenue")
            ratio("EV / EBITDA", ev, get("ebitda"), "Simple enterprise value ÷ annual EBITDA", invalid=ev is not None and ev <= 0)
            ratio("EV / revenue", ev, rev, "Simple enterprise value ÷ annual revenue", invalid=ev is not None and ev <= 0)
        ratio("Earnings yield", eps, price, "Annual basic EPS ÷ period-end close", "%")
        ratio("Dividend yield", get("dps"), price, "Annual dividend per share ÷ period-end close", "%")
        ratio("Dividend payout", get("dps"), eps, "Annual dividend per share ÷ basic EPS", "%")
    return output
