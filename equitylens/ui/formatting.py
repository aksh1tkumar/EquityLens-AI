"""INR presentation and conversions for specific Yahoo fields."""

from equitylens.data.market import number

NA = "—"


def indian(value, decimals=2):
    value = number(value)
    if value is None:
        return NA
    whole, _, part = f"{abs(value):.{decimals}f}".partition(".")
    groups = [whole[-3:]]
    rest = whole[:-3]
    while rest:
        groups.insert(0, rest[-2:])
        rest = rest[:-2]
    return ("−" if value < 0 else "") + ",".join(groups) + ("." + part if part else "")


def money(value):
    return "₹" + indian(value) if number(value) is not None else NA


def compact(value, currency=False):
    value = number(value)
    if value is None or value < 0:
        return NA
    prefix = "₹" if currency else ""
    for threshold, suffix in [(10**12, " lakh Cr"), (10**7, " Cr"), (10**5, " lakh")]:
        if value >= threshold:
            return prefix + indian(value / threshold) + suffix
    return prefix + indian(value, 2 if currency else 0)


def ratio(value, factor=1, suffix="×", precision=2):
    value = number(value)
    return NA if value is None else indian(value * factor, precision) + suffix


def metrics(info):
    # The trailing yield and ROE are fractions. Yahoo's debtToEquity is
    # already in percentage points. Do not infer units from the magnitude.
    eps = info.get("trailingEps") if info.get("financialCurrency") == "INR" else None
    high = number(info.get("fiftyTwoWeekHigh"), positive=True)
    low = number(info.get("fiftyTwoWeekLow"), positive=True)
    if low and high and high < low:
        low = high = None
    dividend = number(info.get("trailingAnnualDividendYield"))
    return {
        "Market cap": compact(info.get("marketCap"), True),
        "P/E (TTM)": ratio(info.get("trailingPE")),
        "EPS (TTM)": money(eps),
        "ROE (TTM)": ratio(info.get("returnOnEquity"), 100, "%"),
        "Debt / equity (MRQ)": ratio(info.get("debtToEquity"), 0.01, precision=3),
        "52-week high": money(high),
        "52-week low": money(low),
        "Div. yield (TTM)": ratio(dividend, 100, "%") if dividend is not None and dividend >= 0 else NA,
    }
