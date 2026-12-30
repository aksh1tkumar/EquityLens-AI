"""Map vendor rows to unique facts. Keep unrounded source units for arithmetic."""

from dataclasses import dataclass, field
import re

import pandas as pd

from equitylens.data.market import number
from equitylens.data.statements import Statements

# Canonical key -> display name and accepted vendor labels, in priority order.
INCOME = {
    "operations": ("Revenue from operations", "OperatingRevenue", "RevenueFromOperations"),
    "revenue": ("Total revenue", "TotalRevenue", "Revenue"),
    "other": ("Other income", "OtherIncome"),
    "cogs": ("Cost of goods sold", "CostOfRevenue", "CostOfGoodsSold"),
    "gross": ("Gross profit", "GrossProfit"),
    "opex": ("Operating expenses", "OperatingExpense", "OperatingExpenses"),
    "operating": ("Operating profit", "OperatingIncome", "OperatingProfit"),
    "ebitda": ("EBITDA", "EBITDA"),
    "da": ("Depreciation and amortisation", "DepreciationAndAmortizationInIncomeStatement",
           "DepreciationAndAmortization", "DepreciationAndAmortisation"),
    "ebit": ("EBIT", "EBIT"),
    "interest": ("Finance costs · interest", "InterestExpense", "FinanceCosts"),
    "pbt": ("Profit before tax", "PretaxIncome", "IncomeBeforeTax"),
    "tax": ("Tax expense", "TaxProvision", "IncomeTaxExpense"),
    "pat": ("Profit after tax incl. NCI", "NetIncomeIncludingNoncontrollingInterests", "ProfitAfterTax"),
    "profit": ("Net profit · common shareholders", "NetIncomeCommonStockholders", "NetIncomeApplicableToCommonShares"),
    "eps": ("Basic EPS", "BasicEPS"),
    "diluted": ("Diluted EPS", "DilutedEPS"),
    "avg_shares": ("Weighted average basic shares", "BasicAverageShares", "WeightedAverageSharesOutstanding"),
    "dps": ("Dividend per share", "DividendPerShare"),
    "nii": ("Net interest income", "NetInterestIncome"),
    "nim": ("Net interest margin", "NetInterestMarginPercent"),
    "gnpa": ("Gross NPA ratio", "GrossNPAPercent"),
    "nnpa": ("Net NPA ratio", "NetNPAPercent"),
    "car": ("Capital adequacy", "CapitalAdequacyRatioPercent"),
    "cost_income": ("Cost to income", "CostToIncomePercent"),
}
BALANCE = {
    "liquid_investments": ("Other short-term investments", "OtherShortTermInvestments"),
    "current_funding": ("Current debt including lease obligations", "CurrentDebtAndCapitalLeaseObligation"),
    "minority": ("Minority interest", "MinorityInterest"),
    "capital": ("Share capital", "CapitalStock", "ShareCapital"),
    "reserves": ("Reserves and surplus", "ReservesAndSurplus"),
    "equity": ("Shareholders’ equity", "StockholdersEquity", "ShareholdersEquity"),
    "common": ("Common equity", "CommonStockEquity"),
    "group_equity": ("Total equity incl. NCI", "TotalEquityGrossMinorityInterest", "TotalEquityIncludingNoncontrollingInterests"),
    "short": ("Short-term borrowings", "CurrentDebt", "ShortTermBorrowings"),
    "long": ("Long-term borrowings", "LongTermDebt", "LongTermBorrowings"),
    "debt": ("Total debt", "TotalDebt"),
    "cl": ("Current liabilities", "CurrentLiabilities", "TotalCurrentLiabilities"),
    "ncl": ("Non-current liabilities", "TotalNonCurrentLiabilitiesNetMinorityInterest", "TotalNonCurrentLiabilities"),
    "liabilities": ("Total liabilities", "TotalLiabilitiesNetMinorityInterest", "TotalLiabilities"),
    "cash": ("Cash and cash equivalents", "CashAndCashEquivalents"),
    "receivables": ("Trade receivables", "AccountsReceivable", "TradeReceivables"),
    "payables": ("Trade payables", "AccountsPayable", "TradePayables"),
    "inventory": ("Inventory", "Inventory", "Inventories"),
    "ca": ("Current assets", "CurrentAssets", "TotalCurrentAssets"),
    "ppe": ("Net property, plant and equipment", "NetPPE", "PropertyPlantEquipmentNet"),
    "intangibles": ("Intangibles excluding goodwill", "OtherIntangibleAssets", "IntangibleAssetsExcludingGoodwill"),
    "nca": ("Non-current assets", "TotalNonCurrentAssets", "NonCurrentAssets"),
    "assets": ("Total assets", "TotalAssets"),
    "shares": ("Ordinary shares outstanding", "OrdinarySharesNumber"),
    "loans": ("Gross advances", "GrossAdvances", "GrossLoans"),
    "deposits": ("Total deposits", "TotalDeposits"),
}
CASH = {
    "cash_da": ("Cash flow D&A", "DepreciationAndAmortization"),
    "cfo": ("Operating cash flow", "OperatingCashFlow", "TotalCashFromOperatingActivities"),
    "cfi": ("Investing cash flow", "InvestingCashFlow", "TotalCashflowsFromInvestingActivities"),
    "cff": ("Financing cash flow", "FinancingCashFlow", "TotalCashFromFinancingActivities"),
    "capex": ("Capital expenditure · signed", "CapitalExpenditure", "CapitalExpenditures"),
    "reported_fcf": ("Reported free cash flow", "FreeCashFlow"),
    "dividends": ("Cash dividends paid", "CashDividendsPaid", "DividendsPaid"),
    "wc_change": ("Change in working capital", "ChangeInWorkingCapital", "ChangesInWorkingCapital"),
    "movement": ("Net change in cash", "ChangesInCash", "ChangeInCash"),
    "fx": ("Exchange effect on cash", "EffectOfExchangeRateChanges", "EffectOfExchangeRateChangesOnCash"),
    "adjustments": ("Other outside cash adjustments", "OtherCashAdjustmentOutsideChangeinCash"),
    "opening": ("Opening cash", "BeginningCashPosition", "CashAtBeginningOfPeriod"),
    "closing": ("Closing cash", "EndCashPosition", "CashAtEndOfPeriod"),
}
SCHEMA = {"Income": INCOME, "Balance": BALANCE, "Cash": CASH}
LABELS = {k: spec[0] for fields in SCHEMA.values() for k, spec in fields.items()}
LABELS.update(fcf="Calculated free cash flow", price="Period-end close")
PER_SHARE = {"eps", "diluted", "dps", "price"}
COUNTS = {"shares", "avg_shares"}
SPECIAL = {"nii", "nim", "gnpa", "nnpa", "car", "cost_income", "loans", "deposits"}
PERCENT = SPECIAL - {"nii", "loans", "deposits"}


def sector(info):
    """Conservative routing when industry metadata is incomplete."""
    industry = str(info.get("industry", "")).casefold()
    category = str(info.get("sector") or "").casefold()
    if "insurance" in industry:
        return "Insurance"
    if "bank" in industry and "non-bank" not in industry and "investment bank" not in industry:
        return "Bank"
    if any(x in industry for x in ("credit services", "mortgage finance", "non-bank", "nbfc")):
        return "NBFC / credit"
    if "financial" in category or not category:
        return "Financial / unclassified"
    return "Non-financial"


@dataclass
class Book:
    source: Statements
    sector: str
    rows: dict = field(default_factory=dict)
    origins: dict = field(default_factory=dict)
    issues: list = field(default_factory=list)
    checks: list = field(default_factory=list)
    basis: str = "Unspecified"

    @property
    def industrial(self):
        return self.sector == "Non-financial"

    @property
    def annual(self):
        return self.source.frequency == "yearly"

    @property
    def dates(self):
        return sorted(self.rows)

    @property
    def unit(self):
        return "₹ crore" if self.source.currency == "INR" else self.source.currency + " million"

    @property
    def scale(self):
        return 10_000_000 if self.source.currency == "INR" else 1_000_000


def previous(date, months):
    """Match exact periods, including month ends and leap years."""
    earlier = date - pd.DateOffset(months=months)
    return earlier + pd.offsets.MonthEnd(0) if date.is_month_end else earlier


def slug(label):
    return re.sub("[^a-z0-9]", "", str(label).casefold())


def normalize(source, info, daily=None):
    book = Book(source, sector(info), issues=list(source.errors), basis=source.basis)
    if source.frequency not in ("yearly", "quarterly"):
        raise ValueError("TTM cannot be mixed with annual or quarterly reports.")
    if info.get("symbol") != source.symbol or info.get("financialCurrency") != source.currency:
        book.issues.append("Symbol or reporting currency mismatch. Statements withheld.")
        return book
    # Require consistent explicit provider metadata. Do not infer scope from sector or earnings.
    def scope(value):
        if not isinstance(value, str) or not value.strip() or value.strip().lower()=="unspecified":
            return None
        return {"consolidated":"Consolidated", "standalone":"Standalone",
                "stand-alone":"Standalone"}.get(value.strip().lower(),value.strip())

    declared=scope(source.basis)
    labels=[]
    for frame in source.frames.values():
        attrs=frame.attrs
        values=[scope(attrs.get(key)) for key in ("basis","statementBasis","financialStatementType")]
        if isinstance(attrs.get("isConsolidated"),bool):
            values.append("Consolidated" if attrs["isConsolidated"] else "Standalone")
        labels.extend([v for v in values if v] or [declared])
    scopes={v for v in [declared,*labels] if v}
    if len(scopes) > 1:
        book.issues.append("Mixed standalone and consolidated statements withheld.")
        return book
    if scopes and None not in labels:
        book.basis = next(iter(scopes))
    elif scopes:
        book.issues.append("Partially specified accounting basis. Mixed-scope comparisons withheld.")
        return book

    for kind, fields in SCHEMA.items():
        df = source.frames.get(kind)
        if df is None or df.empty:
            book.issues.append(f"{kind} statement missing.")
            continue
        meta = df.attrs
        if (meta.get("currency", source.currency) != source.currency or meta.get("unit", "units") != "units"
                or meta.get("frequency", source.frequency) != source.frequency
                or meta.get("symbol", source.symbol) != source.symbol):
            book.issues.append(f"{kind} withheld · inconsistent units, currency, listing or frequency.")
            continue
        index = {}
        for i, name in enumerate(df.index):
            index.setdefault(slug(name), []).append(i)
        dates = pd.to_datetime(df.columns, errors="coerce").normalize()
        for date in dates.unique():
            if pd.isna(date) or date.date() > source.fetched.date():
                book.issues.append(f"{kind} · invalid or future period withheld.")
                continue
            cols = [j for j, dt in enumerate(dates) if dt == date]
            if len(cols) > 1:
                book.issues.append(f"{kind} · duplicate period {date.date()}. Conflicting cells withheld.")
            for key, (_, *aliases) in fields.items():
                hits = [(str(df.index[i]), number(df.iat[i, j])) for alias in aliases
                        for i in index.get(slug(alias), []) for j in cols]
                hits = [(label, v) for label, v in hits if v is not None]
                if not hits:
                    continue
                if len({v for _, v in hits}) > 1:
                    book.issues.append(f"{date.date()} · conflicting {LABELS[key]} entries withheld.")
                    continue
                label, value = hits[0]
                book.rows.setdefault(date, {})[key] = value
                book.origins[date, key] = f"{kind} · {label}"

    # Keep an opening observation for long comparisons, without filling gaps.
    book.rows = {d: book.rows[d] for d in book.dates[-(11 if book.annual else 8):]}
    for date, row in book.rows.items():
        if book.industrial and "ebitda" not in row and {"ebit", "da"} <= row.keys():
            row["ebitda"] = row["ebit"] + row["da"]
            book.origins[date, "ebitda"] = "Calculated · EBIT + income statement D&A"
        if "capex" in row and row["capex"] > 0:
            book.issues.append(f"{date.date()} · positive capex sign. Calculated FCF withheld.")
        elif "cfo" in row and "capex" in row:
            row["fcf"] = row["cfo"] + row["capex"]
            book.origins[date, "fcf"] = "Calculated · operating cash flow + signed capex"
        if daily is not None and source.currency == "INR":
            add_price(book, date, daily)
    return book


def add_price(book, date, bars):
    """Never combine today's price with an earlier fiscal year's earnings."""
    if bars.empty or "Stock Splits" not in bars or "Close" not in bars:
        return
    dates = bars.index.tz_localize(None).normalize()
    pos = dates.searchsorted(date, side="right") - 1
    if pos < 0 or date - dates[pos] > pd.Timedelta(days=7):
        return
    if bars["Stock Splits"].iloc[pos + 1:].ne(0).any():
        return
    price = number(bars.Close.iloc[pos], positive=True)
    if price is not None:
        book.rows[date]["price"] = price
        book.origins[date, "price"] = f"Yahoo daily close · {dates[pos].date()}"
