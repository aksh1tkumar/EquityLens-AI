# Financial statements

## Statement reconciliation

Research text uses the statement currency and scale for amounts throughout. A ratio comparison cannot override this unit. Debt, cash, sales and cash flow carry currency. Debt divided by equity, interest coverage and liquidity ratios carry ×. The amount audit uses the selected financial year. Price and valuation dates can differ. A missing period is never interpolated. Report differences are disclosed in dashboard footers and in the PDF. Consult original notes for corporate actions, non-controlling interests, tax bridges and cash adjustments.

## Links between modules

The annual book feeds valuation and peers, health and risk and the rule-based research summary. Keep closing share counts distinct from weighted shares. The DCF uses forward unlevered FCFF. The existing calculated FCF remains historical operating cash flow plus signed capex. A fiscal closing quote, current market quote and reporting date are separate observations. No historical score is inferred from a restated table.

Additional valuation mappings include OtherShortTermInvestments, CurrentDebtAndCapitalLeaseObligation, MinorityInterest and cash flow DepreciationAndAmortization. The last field remains separate from income D&A. It can support a projection driver and never fills the income-statement EBITDA calculation.

## Read a company like an analyst

Start with the company, exchange, currency and period ending date. Ask who owns the profit, which assets generated it and whether cash followed earnings. A high return can reflect strong profits, a small equity base or both. Read the annual report before drawing conclusions.


## Source and comparability

- [yfinance](https://github.com/ranaroussi/yfinance) retrieves Yahoo Finance statements for local research. This is a secondary source. Check the signed filings for restatements, unusual items and precise definitions. This application does not redistribute filings or authenticate the audit opinion.
- The app requests the full available yearly or quarterly income statement, balance sheet and cash flow separately. It retains up to ten annual periods plus an opening observation and up to eight quarters. Dates are actual period ends in chronological order. Partial periods can have only a few fields. The provider commonly supplies just four years of comparable income data.
- A balance sheet measures a point in time. Income and cash flow cover an interval. The app matches the same end date and frequency. Annual and quarterly statements are separate. Trailing twelve months (TTM) in the price dashboard is a separate provider snapshot. Never add an annual result to quarterly results.
- Scope appears as consolidated, standalone or unspecified when known. Conflicting or partly specified scope is withheld. Yahoo often omits scope. Unspecified does not establish consolidation. NCI means the portion belonging to non-controlling shareholders of subsidiaries.
- Arithmetic uses the provider's full units before display rounding. Divide INR totals by 1,00,00,000 for ₹ crore. Divide other currency totals by 1,000,000 for millions in that currency. Share counts display in millions. Per-share amounts stay in individual currency units. Ratios use the same scale in numerator and denominator. No FX rate is assumed. An INR quote can accompany USD accounts, as with [Infosys IFRS results](https://www.infosys.com/investors/reports-filings/financials/financials-ifrs.html).
- Duplicate dates are flagged. Agreeing facts are kept once. Conflicting observations are withheld. Non-finite values, future dates and incompatible units, currencies, frequencies and symbols cannot be used. Unlike a reported zero, a missing fact has no known value. When source metadata is absent, scale errors cannot always be detected.
- **N/A** means the required data or a comparable period is unavailable. **Not meaningful** means the calculation would mislead, such as dividing by zero, a negative base or negative earnings in P/E. A loss can still yield a negative profit margin or ROE when the denominator is positive. A negative equity ratio or book value can be informative. Never interpret negative equity as cheap P/B.
- The source field panel shows the exact mapping for each date. The raw table preserves the unscaled DataFrame returned by yfinance before normalisation. It is available during the local cache lifetime, not a permanent archive. Data is cached by full symbol, frequency and currency for six hours. Refresh retrieves a fresh set. Quote time and statement retrieval time differ from the date a filing was published.

## Ratio conventions

Multiply a fraction by 100 for a percentage. A multiple of 2× means twice the base. An average is the sum of opening and closing values divided by two. Opening means the exact previous fiscal year-end or quarter-end, with month-end and leap-year handling. The engine never replaces a missing opening balance with the closing one. Quarterly flows, turnover and returns are for that quarter, without multiplying by four.

Revenue in ratios means **total revenue**. Common profit means income attributable to ordinary shareholders. PAT includes NCI. CFO is operating cash flow. EBIT is earnings before interest and taxes. Operating profit is a distinct source line. EBITDA uses the reported value, or an explicitly labelled calculation of EBIT plus income-statement depreciation and amortisation (D&A) when both are present for a non-financial company. Normalised EBITDA and cash-flow depreciation are not substitutes.

### Profitability

| Measure | Inputs and formula | How to read it |
| --- | --- | --- |
| Gross margin | Gross profit ÷ revenue × 100 | Sales left after direct costs, subject to revenue classification. |
| EBITDA margin | EBITDA ÷ revenue × 100 | Earnings before financing, tax and D&A per ₹100 of revenue. This is not cash flow. |
| Operating margin | Operating profit ÷ revenue × 100 | Operating earnings per ₹100 of revenue. |
| Net profit margin | Common profit ÷ revenue × 100 | Amount retained for ordinary owners after costs and tax. |
| ROE | Common profit ÷ average shareholders’ equity × 100 | Return on owners’ funds. Requires positive opening and closing equity. |
| ROA | PAT including NCI ÷ average assets × 100 | Group earnings relative to resources deployed. |
| ROCE | EBIT ÷ average capital employed × 100 | Pre-tax return on long-term funding. Calculate assets minus current liabilities at each endpoint before averaging. |
| ROIC | EBIT × (1 − effective tax rate) ÷ average invested capital × 100 | After-tax operating return using a simplified capital base. Invested capital = total debt + shareholders’ equity − cash. Effective tax rate = tax expense ÷ positive pre-tax profit, restricted to 0–100%. Both capital endpoints must be positive. |

### Liquidity and solvency

| Measure | Inputs and formula | How to read it |
| --- | --- | --- |
| Current ratio | Current assets ÷ current liabilities | Short-term asset cover. |
| Quick ratio | (Current assets − inventory) ÷ current liabilities | Cover excluding inventory. Prepayments remain in this convention. |
| Cash ratio | Cash and equivalents ÷ current liabilities | Immediate cover from cash alone. |
| Net working capital | Current assets − current liabilities | Net resources tied up in short-term balances. |
| Debt/equity | Total debt ÷ shareholders’ equity | Borrowings per unit of owners’ funds. |
| Debt/assets | Total debt ÷ assets × 100 | Asset base financed through debt. |
| Interest coverage | EBIT ÷ interest expense | Capacity to service interest. Negative EBIT is shown. Non-positive expense cannot measure cover. |
| Net debt | Total debt − cash and equivalents | Debt after available cash. A negative result indicates net cash on this definition. |
| Net debt/EBITDA | Net debt ÷ positive annual EBITDA | Leverage relative to one year's earnings before D&A. Excluded for quarters. |
| Equity ratio | Shareholders’ equity ÷ assets × 100 | Proportion of assets represented by shareholders’ funds. |

Total debt follows the provider and may include leases. Borrowing components exclude separately presented leases. Missing borrowings do not imply zero debt.

### Efficiency

Use actual elapsed calendar days between matched period ends. Cost of goods sold (COGS) is the cost of revenue line. Total sales approximate credit sales and COGS approximates purchases. Both are explicit analytical conventions. Differences in cash sales, inventory changes or supplier arrangements can materially affect the estimates.

| Measure | Inputs and formula | How to read it |
| --- | --- | --- |
| Asset turnover | Revenue ÷ average assets | Revenue generated per unit of assets. |
| Inventory turnover | COGS ÷ average inventory | Number of times inventory moved during the period. |
| Receivables turnover | Revenue ÷ average trade receivables | Approximate customer collection cycles. |
| Payables turnover | COGS ÷ average trade payables | Approximate supplier payment cycles. |
| Days sales outstanding (DSO) | Average receivables × days ÷ revenue | Estimated days to collect from customers. |
| Days inventory outstanding (DIO) | Average inventory × days ÷ COGS | Estimated days inventory is held. |
| Days payable outstanding (DPO) | Average payables × days ÷ COGS | Estimated time before paying suppliers. |
| Cash conversion cycle | DSO + DIO − DPO | Days between paying for inputs and collecting sales. A negative result can occur in prepaid businesses. |

### Cash flows

| Measure | Inputs and formula | How to read it |
| --- | --- | --- |
| Free cash flow (FCF) | CFO + signed capex | Cash after capital investment. Capex outflow is negative. A positive capex entry is flagged and calculated FCF is withheld. |
| Operating cash margin | CFO ÷ revenue × 100 | Cash generated per ₹100 of revenue. |
| Free cash margin | Calculated FCF ÷ revenue × 100 | Cash left after capex per ₹100 of revenue. |
| CFO/net income | CFO ÷ positive common profit | Conversion of reported profit to cash. Group cash can include NCI. |
| Cash flow/debt | CFO ÷ average debt × 100 | Period operating cash relative to borrowings. |
| Capex/revenue | −signed capex ÷ revenue × 100 | Reinvestment intensity, with outflow shown as a positive spend. |

Reported FCF stays separate. The engine never inserts the reported subtotal in place of a missing calculated FCF. Cash dividends paid can differ from dividends declared per share.

### Valuation and per-share information

Price is the last available closing price on or before the fiscal date, at most seven calendar days earlier. The chart provider supplies split-adjusted history. The app withholds a price if the split column is missing or a subsequent recorded split could distort the comparison. Historical corporate actions and restatements can still affect comparability. This is a retrospective comparison, not a claim that accounts were available to investors on that date.

Period-end market cap = price × closing ordinary shares. Simple enterprise value (EV) = this market cap + net debt. This simplified EV excludes separate preferred stock, NCI and investment adjustments. It can differ from an acquisition valuation. Only P/B, book value and EPS are shown for quarterly periods in this group. No price ratio combines different currencies.

| Measure | Inputs and formula | How to read it |
| --- | --- | --- |
| P/E | Price ÷ positive annual basic EPS | Price per unit of earnings. |
| P/B | Market cap ÷ positive common equity | Price relative to book funds of ordinary shareholders. |
| P/S | Market cap ÷ annual revenue | Price relative to sales before costs. |
| EV/EBITDA | Positive simple EV ÷ positive annual EBITDA | Enterprise price relative to earnings before financing, taxes and D&A. |
| EV/revenue | Positive simple EV ÷ annual revenue | Enterprise price per unit of revenue. |
| Earnings yield | Annual basic EPS ÷ price × 100 | Earnings per ₹100 of share price. Negative for losses. |
| Dividend yield | Annual dividend per share ÷ price × 100 | Declared income relative to the period-end price. |
| Dividend payout | Annual dividend per share ÷ positive basic EPS × 100 | Part of earnings distributed. Can exceed 100%. |
| Book value per share | Common equity ÷ closing ordinary shares | Accounting value per share at period end. |
| EPS | Source basic EPS. Independently check common profit ÷ weighted average basic shares. | Earnings earned per ordinary share. Diluted EPS is separately reported and may reflect potential shares. |

## Growth

Compare matching periods using (new ÷ old − 1) × 100. Annual YoY and quarterly YoY look back exactly 12 months. QoQ looks back three months. A positive starting value that falls to zero has growth of −100%. Do not report conventional percentage growth from a zero or negative base or into a loss. For EBIT, EBITDA, common profit and EPS, opposite signs are labelled as profit-to-loss or loss-to-profit transitions.

Compound annual growth rate over n years is [(ending value ÷ starting value)^(1/n) − 1] × 100. Use 3, 5 or 10 **elapsed** years, with both endpoints positive. For example, March 2023 to March 2026 is three years even though four annual dates are displayed. A missing endpoint prevents calculation. CAGR summarises endpoints and cannot establish steady year-by-year growth.

Growth covers total revenue, EBITDA, EBIT, common profit, basic EPS, assets, shareholders’ equity, debt, CFO and calculated FCF where appropriate. ROE card changes are percentage points, calculated by subtracting last year's same-period ROE. All charts use the displayed dates. Calculation lookbacks can extend earlier than the visible window. Missing chart observations are left blank.

## Sector handling

Yahoo industry and sector labels determine routing. This is a screen, not a determination of legal or regulatory status. Banks and credit providers use interest income measures. Credit Services, Mortgage Finance and non-bank lending labels route to NBFC / credit. Insurance companies use a separate view. Unknown and other financial industries receive a conservative restricted view.

- Banks and lenders show net interest income (interest earned less interest incurred) when directly reported. Bank credit/deposits = gross advances ÷ deposits × 100. Net loans cannot replace gross advances.
- Net interest margin describes net interest earned on average earning assets. Gross and net NPA ratios measure problem loans before and after provisioning on their respective loan bases. Capital adequacy compares regulatory capital to risk-weighted assets. Cost-to-income measures operating expense relative to applicable operating income. These five percentages require explicitly reported percentage fields. The engine does not infer regulatory inputs. They are commonly unavailable.
- Financial institutions retain ROE, ROA, applicable equity multiples and shareholder measures. Industrial turnover, margin, EV, gearing, working-capital and cash-stress rules are excluded. Bank funding has a different economic role from industrial borrowing. Insurer combined ratios and solvency require separate disclosures.
- Statement tables can still show underlying reported balances. The price dashboard shows separate vendor snapshot figures, including TTM measures, not the historical ratios calculated here.

## Accounting checks

Each check compares independently reconstructed and reported values without changing the original. Tolerance is the larger of 1.5 display units (crore or million) and 0.01% of the reported amount. EPS allows the larger of 0.02 currency units and 0.1% of reported EPS. These are screening settings, not audit materiality standards. Missing required fields give an incomplete check. Differences can reflect timing, rounding, classification, restatements or a provider problem. They do not establish an accounting error.

- Assets = liabilities + total equity including NCI. Check current plus non-current totals separately for both assets and liabilities.
- Cash movement = CFO + investing + financing. Closing cash = opening + movement + separately reported exchange effect and outside adjustments. Unreported adjustments cannot be verified. Restricted cash can affect comparisons.
- Gross profit = operating revenue − COGS. Operating profit = gross profit − operating expenses. PAT = pre-tax profit − tax, subject to discontinued operations and other adjustments. Verify EBITDA = EBIT + D&A only if EBITDA was independently reported.
- Compare reported and calculated FCF. Check basic EPS as above. Differences near thousand, million or crore scale factors are highlighted as possible unit issues. Check duplicate, missing and inconsistent fields before trusting a ratio.
- A source difference is a request to inspect the underlying inputs. Arithmetic is independently exercised in the offline test suite. The app never adjusts a balance to make a test pass.

## Review rules

Defaults are in `Thresholds` and `review` in `equitylens/analytics/review.py`. These are analyst-selected screening cut-offs, not universal standards. Annual mode compares consecutive fiscal years and quarterly mode compares consecutive quarters. Check seasonality. Missing observations suppress the relevant rule.

| Severity | Trigger | Follow-up question |
| --- | --- | --- |
| High | Negative equity | Has the equity cushion been exhausted? |
| High | Assets differ from liabilities plus total equity beyond tolerance | Are scope, NCI and units aligned? |
| High | Industrial EBIT/interest below 1.5× | Is the interest buffer thin? |
| High | Industrial CFO below zero | Did routine operations use cash? |
| Medium | Two consecutive declines in revenue (NII for lenders), common profit or ROE | Is the decline persistent across comparable periods? |
| Medium | Two consecutive declines in industrial EBITDA margin or ROCE | Is the business generating less income per sale or capital unit? |
| Medium | Industrial debt increases twice in succession | Are repayment commitments growing? |
| Medium | Industrial FCF negative for two consecutive periods | How is investment being financed? |
| Medium | Industrial common profit rises while CFO falls | How does the profit-to-cash bridge change? |
| Medium | Receivables or inventory grow positively and exceed sales growth by more than 20 percentage points | Is more funding tied up in the operating cycle? |
| Medium | Current ratio falls below 1× and is declining | Is short-term coverage shrinking? |
| Low | Closing ordinary share count rises more than 10% | Check splits and bonus shares before assuming dilution. |
| Low | Absolute change of at least 50% from a positive base in revenue or NII, profit or assets | Does the filing explain a large movement? |

Insights summarise available earnings, income and ROE. Two successive increases ending above zero can support a strength. Two declines, negative CFO, falling margin despite growing revenue, or falling cash conversion merit review. The engine also compares debt growth with equity growth, CFO with positive profit over two consecutive periods, and rising net margin with falling debt/equity. Every observation includes dated values. No rule establishes a cause, misconduct or an overall company rating.

## Field mapping reference

Matching ignores spaces, punctuation and case. The following are accepted input labels. Equivalent facts must agree. The engine does not infer reserves from retained earnings or treat net non-operating income as all other income. Original source labels and dates remain available in the individual statement tabs.

| Display field | Accepted provider fields |
| --- | --- |
| Revenue from operations | `OperatingRevenue`, `RevenueFromOperations` |
| Total revenue | `TotalRevenue`, `Revenue` |
| Other income | `OtherIncome` |
| Cost of goods sold | `CostOfRevenue`, `CostOfGoodsSold` |
| Gross profit | `GrossProfit` |
| Operating expenses | `OperatingExpense`, `OperatingExpenses` |
| Operating profit | `OperatingIncome`, `OperatingProfit` |
| EBITDA | `EBITDA` |
| Depreciation and amortisation | `DepreciationAndAmortizationInIncomeStatement`, `DepreciationAndAmortization`, `DepreciationAndAmortisation` |
| EBIT | `EBIT` |
| Finance costs · interest | `InterestExpense`, `FinanceCosts` |
| Profit before tax | `PretaxIncome`, `IncomeBeforeTax` |
| Tax expense | `TaxProvision`, `IncomeTaxExpense` |
| Profit after tax incl. NCI | `NetIncomeIncludingNoncontrollingInterests`, `ProfitAfterTax` |
| Net profit · common shareholders | `NetIncomeCommonStockholders`, `NetIncomeApplicableToCommonShares` |
| Basic EPS | `BasicEPS` |
| Diluted EPS | `DilutedEPS` |
| Weighted average basic shares | `BasicAverageShares`, `WeightedAverageSharesOutstanding` |
| Dividend per share | `DividendPerShare` |
| Net interest income | `NetInterestIncome` |
| Net interest margin | `NetInterestMarginPercent` |
| Gross NPA ratio | `GrossNPAPercent` |
| Net NPA ratio | `NetNPAPercent` |
| Capital adequacy | `CapitalAdequacyRatioPercent` |
| Cost to income | `CostToIncomePercent` |
| Share capital | `CapitalStock`, `ShareCapital` |
| Reserves and surplus | `ReservesAndSurplus` |
| Shareholders’ equity | `StockholdersEquity`, `ShareholdersEquity` |
| Common equity | `CommonStockEquity` |
| Total equity incl. NCI | `TotalEquityGrossMinorityInterest`, `TotalEquityIncludingNoncontrollingInterests` |
| Short-term borrowings | `CurrentDebt`, `ShortTermBorrowings` |
| Long-term borrowings | `LongTermDebt`, `LongTermBorrowings` |
| Total debt | `TotalDebt` |
| Current liabilities | `CurrentLiabilities`, `TotalCurrentLiabilities` |
| Non-current liabilities | `TotalNonCurrentLiabilitiesNetMinorityInterest`, `TotalNonCurrentLiabilities` |
| Total liabilities | `TotalLiabilitiesNetMinorityInterest`, `TotalLiabilities` |
| Cash and cash equivalents | `CashAndCashEquivalents` |
| Trade receivables | `AccountsReceivable`, `TradeReceivables` |
| Trade payables | `AccountsPayable`, `TradePayables` |
| Inventory | `Inventory`, `Inventories` |
| Current assets | `CurrentAssets`, `TotalCurrentAssets` |
| Net property, plant and equipment | `NetPPE`, `PropertyPlantEquipmentNet` |
| Intangibles excluding goodwill | `OtherIntangibleAssets`, `IntangibleAssetsExcludingGoodwill` |
| Non-current assets | `TotalNonCurrentAssets`, `NonCurrentAssets` |
| Total assets | `TotalAssets` |
| Ordinary shares outstanding | `OrdinarySharesNumber` |
| Gross advances | `GrossAdvances`, `GrossLoans` |
| Total deposits | `TotalDeposits` |
| Operating cash flow | `OperatingCashFlow`, `TotalCashFromOperatingActivities` |
| Investing cash flow | `InvestingCashFlow`, `TotalCashflowsFromInvestingActivities` |
| Financing cash flow | `FinancingCashFlow`, `TotalCashFromFinancingActivities` |
| Capital expenditure · signed | `CapitalExpenditure`, `CapitalExpenditures` |
| Reported free cash flow | `FreeCashFlow` |
| Cash dividends paid | `CashDividendsPaid`, `DividendsPaid` |
| Change in working capital | `ChangeInWorkingCapital`, `ChangesInWorkingCapital` |
| Net change in cash | `ChangesInCash`, `ChangeInCash` |
| Exchange effect on cash | `EffectOfExchangeRateChanges`, `EffectOfExchangeRateChangesOnCash` |
| Other outside cash adjustments | `OtherCashAdjustmentOutsideChangeinCash` |
| Opening cash | `BeginningCashPosition`, `CashAtBeginningOfPeriod` |
| Closing cash | `EndCashPosition`, `CashAtEndOfPeriod` |

# Technical analysis and ownership

## Reading the data

The chart uses daily Yahoo Finance bars for the selected exchange listing. The dates follow India time. The most recent candle may still be forming. Lengths count available trading observations. A missing trading date can lengthen the calendar span of an indicator. Indicators run on all available history before a chart range is selected. The app drops future bars, duplicate timestamps and invalid closes, withholds malformed ranges and preserves missing volume. A blank, dash or N/A means insufficient or unavailable data.

O, H, L and C denote Yahoo open, high, low and close in INR on its split-adjusted trading basis with automatic dividend adjustment disabled. V is shares traded. A is Yahoo adjusted close including its corporate action adjustments. The dashboard price move and price levels use C. Return statistics, beta and the benchmark comparison use A. Missing A stays unavailable. The Overview price chart continues to show price change excluding dividends. Historical series can be revised by the provider.

Stock snapshots are cached for three minutes and technical calculations for five. The calculation cache includes ticker and history. Nifty 50 history is requested only on Technicals and shared for 15 minutes. Refresh on that page invalidates the benchmark and selected snapshot. Yahoo rate limits pause requests for two minutes. The index can have a different latest date. See the page for stock retrieval time, last bar and benchmark coverage.

## Indicator conventions

For recursive averages the first value is the arithmetic mean of n consecutive inputs. Subsequent values use previous average + α × (input − previous average). EMA uses α = 2/(n+1). Wilder smoothing uses α = 1/n. A gap in a required series restarts the seed for that series.

| Measure | Calculation and reading |
| --- | --- |
| SMA 20, 50, 100, 200 | Mean of the last n closes. C above an average is bullish, below is bearish, equal is neutral. Longer averages move more slowly. |
| EMA 12 and 26 | Recursive average of C. Same close comparison as SMA, with more weight on recent observations. |
| Golden and death crosses | The 50-session SMA moves from at or below the 200-session SMA to above it, or from at or above to below for a death cross. Both averages must exist on both dates. Event tables report the confirmation close. |
| True range and ATR 14 | TR is the greatest of H−L, absolute H−prior C and absolute L−prior C. ATR is Wilder's 14-period average of TR. Larger INR ranges indicate wider price swings. The implementation requires prior H, L and C. |
| ADX 14 | Compare H−prior H and prior L−L. Keep only the larger positive movement as +DM or −DM and set the other to zero. Ties give zero for both. Each DI is 100 × Wilder average of its DM / ATR. DX is 100 × absolute DI difference / DI sum. ADX is the Wilder average of 14 DX values. First valid after 28 complete bars at earliest. Below 25 is neutral. Otherwise higher +DI is bullish and higher −DI is bearish. Undefined denominators stay unavailable. |
| RSI 14 | Wilder averages G and D of positive and absolute negative close changes, counting the opposite direction as zero. RSI = 100 G/(G+D). Flat runs use 50. Above 55 is bullish, below 45 bearish, otherwise neutral. The separate momentum description uses ≥70 for elevated and ≤30 for subdued. |
| MACD 12/26/9 | EMA 12 − EMA 26. Signal is EMA 9 of MACD. Histogram is MACD − signal. Positive histogram is bullish and negative bearish. Signal needs 34 closes. |
| Stochastic 14/3 | %K = 100 × (C − lowest L over 14)/(highest H over 14 − lowest L over 14). %D is a three-value mean of %K. %K above %D is bullish and below is bearish. The 20 and 80 lines provide range context. |
| ROC 12 | 100 × (A / A twelve sessions earlier − 1). Rising adjusted price gives a bullish classification, falling gives bearish. |
| Bollinger bands | SMA 20 plus and minus twice the population standard deviation of 20 closes. Wider bands indicate greater dispersion. |
| Historical volatility | Sample standard deviation of 20 consecutive log ratios ln(A / prior A) × √252 × 100. Assumes 252 sessions per year. The commentary compares adjacent estimates. |
| Drawdown and maximum drawdown | 100 × (A / highest observed A to date − 1). Worst observed decline is the minimum since history began. Both require two valid prices. Gaps can conceal peaks or troughs. |
| 52-week distances | 100 × (C / extreme − 1). Use maximum H and minimum L in the trailing 364 calendar days, excluding the left endpoint. Require 364 elapsed days, at least 200 observations and a complete relevant field within available rows. Negative high distance is below the high. |
| Benchmark | Align adjusted stock and [Nifty 50](https://www.niftyindices.com/indices/equity/broad-based-indices/nifty--50) (^NSEI) on common dates. Each line shows 100 × (value / first common valid value in range − 1). The index is a price index. Stock adjustments can include dividends, so this is not a matched total-return comparison. |
| Beta | Rolling sample covariance of stock and index simple returns divided by sample index variance. Use 252 paired changes across 253 matched observations. Near-zero variance (≤10⁻¹⁴) is suppressed. Beta measures historical sensitivity. No stale beta is carried forward. |

**Overall trend** is bullish only for C > SMA 50 > SMA 200, bearish only for C < SMA 50 < SMA 200, neutral otherwise. Missing inputs mean insufficient data. The other classifications are independent diagnostics with no vote in the trend. Equal comparisons are neutral. The score comparisons ignore numerical noise below ten decimal places. These are historical descriptions, with no personalised trading advice.

Calculation references include ChartSchool on [ADX](https://chartschool.stockcharts.com/table-of-contents/technical-indicators-and-overlays/technical-indicators/average-directional-index-adx), [RSI](https://chartschool.stockcharts.com/table-of-contents/technical-indicators-and-overlays/technical-indicators/relative-strength-index-rsi) and [MACD](https://chartschool.stockcharts.com/table-of-contents/technical-indicators-and-overlays/technical-indicators/macd-moving-average-convergence-divergence-oscillator). Thresholds and minimum coverage are local analysis choices.

## Estimated levels

At each close inspect the last five H or L values. A unique central maximum or minimum becomes a swing high or low on the fifth bar. Nothing is plotted retroactively. Keep the latest confirmed pivot of each kind for up to 60 observations including confirmation. Show resistance while C is at or below the swing high, support while C is at or above the swing low. A level can reappear when price returns to that side. Distance is 100 × (C / level − 1).

A breakout crosses from at or below yesterday's confirmed high to above it. A breakdown crosses from at or above yesterday's confirmed low to below it. Events use the previous pivot even if a new one confirms today. These historical estimates can fail and provide no guarantee of a future level.

## Market activity

- Price and volume moves are 100 × (latest / prior − 1) for C and V respectively. Their signs describe the relationship. A zero denominator is unavailable.
- Average volume is the previous 20 sessions excluding the current session. Relative volume is V / that average. At least 2× triggers the unusual-volume observation. Trend is 100 × (latest five-session mean V / preceding five-session mean V − 1).
- On-balance volume starts at zero as a reference. Add V for a rising close, subtract V for a falling close and leave unchanged on a flat close. Missing subsequent volume interrupts the cumulative series. Direction is more useful than its absolute starting value.
- The 20-session pressure estimate is the sum of V × [2(C−L)/(H−L) − 1] divided by the sum of V. A zero range or zero total volume makes the estimate unavailable. Scores above +0.2 suggest buying pressure and below −0.2 suggest selling pressure, with neutral in between. This measures where closes fall within ranges, weighted by volume. Every trade has a buyer and seller. No participant, trade direction, order book, institution or delivery data is inferred.
- C × V is an approximate INR liquidity measure. Actual turnover depends on executed prices. Session VWAP is an estimate using cumulative sum of V × (H+L+C)/3 divided by cumulative V, starting at 09:15 IST. Require contiguous five-minute bars with complete inputs from the open through the last available bar on the latest daily date. Last start time must be at or before 15:25. Show the actual bar time. Special sessions and incomplete feeds can prevent display.

## Filing provenance and comparisons

The optional private TCS archive contains observations transcribed from the following issuer disclosures. The app selects this company-level archive for a matching TCS listing and company name. It never fetches PDFs at runtime. June 2026 remains unavailable. No interpolation is performed.

- [TCS · Sep 30 2026](https://www.tcs.com/content/dam/tcs/investor-relations/financial-statements/2026-27/q2/Shareholding%20Pattern%20%26%20Capital%20Structure/Shareholding%20Pattern%20as%20on%20Sep%2030%2C%202026.pdf)
- [TCS · Mar 31 2026](https://www.tcs.com/content/dam/tcs/investor-relations/financial-statements/2025-26/q4/Shareholding%20Pattern%20%26%20Capital%20Structure/Shareholding%20Pattern%20as%20on%20Mar%2031%2C%202026.pdf)
- [TCS · Dec 31 2025](https://www.tcs.com/content/dam/tcs/investor-relations/financial-statements/2025-26/q3/Shareholding%20Pattern%20%26%20Capital%20Structure/Shareholding%20pattern%20as%20on%20December%2031%2C%202025.pdf)
- [TCS · Sep 30 2025](https://www.tcs.com/content/dam/tcs/investor-relations/financial-statements/2025-26/q2/Shareholding%20Pattern%20%26%20Capital%20Structure/Shareholding%20Pattern%20as%20on%20Sep%2030%2C%202025.pdf)
- [TCS · Jun 30 2025](https://www.tcs.com/content/dam/tcs/investor-relations/financial-statements/2025-26/q1/Shareholding%20Pattern%20%26%20Capital%20Structure/Shareholding%20Pattern%20as%20on%20Jun%2030%2C%202025.pdf)
- [TCS · Mar 31 2025](https://www.tcs.com/content/dam/tcs/investor-relations/financial-statements/2024-25/q4/Shareholding%20Pattern%20%26%20Capital%20Structure/Shareholding%20Pattern%20as%20on%20Mar%2031%2C%202025.pdf)
- [TCS · Dec 31 2024](https://www.tcs.com/content/dam/tcs/investor-relations/financial-statements/2024-25/q3/Shareholding%20Pattern%20%26%20Capital%20Structure/Shareholding%20Pattern%20as%20on%20Dec%2031%2C%202024.pdf)

Promoter and public share counts use Table I holdings, excluding any distinction in dematerialised counts. Other covers non-promoter non-public holdings. Pledged uses the issuer declaration of no pledge for the covered periods. In Table III, FPI is the combined Category I and II share count divided by total outstanding × 100. Direct investments are excluded. DII uses the domestic institutions subtotal. Mutual funds and insurance use their respective published percentages. Public government uses the government subtotal in shares divided by outstanding × 100. Retail covers resident individuals holding up to ₹2 lakh of nominal share capital. Published percentages may be rounded. A display of zero for pledging needs explicit support. Yahoo outstanding and float counts remain unverified profile snapshots with unknown reporting dates. Public ownership and free float are distinct.

Use only promoter group + public + other for the distribution. Require 100% within 0.05 percentage points. FPI, DII, public government and retail are separate public subsets. Mutual funds and insurance sit inside DII. Pledged is a percentage of the promoter stake. Missing percentages stay blank.

Compare only exact quarter ends one and four quarters earlier. Subtract percentages to obtain percentage points (pp), and counts to obtain changes in shares. The latest eight calendar quarters are the maximum window. Institutional changes of at least 1 pp in absolute value are highlighted. Corporate actions can move percentages without any trade. No reason for a change is inferred.

## Import contract

Use the listing-specific CSV template, a single plain XLSX worksheet or a UTF-8 JSON array with a flat object per disclosure. Each file is limited to 1 MiB. The Excel reader bounds decompression and rejects external links, worksheet formulas, macros, formatted percentages and error cells. Use plain numbers without separators, currency signs or % signs. Use a source reference as plain text. The app does not visit uploaded links. A successful validation checks structure and arithmetic. It cannot authenticate an uploaded disclosure.

- Use the selected company name and exact exchange-qualified ticker. Use ISO dates (YYYY-MM-DD) through today in India. Every row needs a source.
- For holdings supply quarter, promoter, public and other. Optional fields are fpi, dii, mutual_funds, insurance, government, retail, pledged, shares and float. Use 0–100 percentages and whole share counts. Leave unavailable optional values empty. One row per quarter, at most eight within the same eight-quarter window.
- For transactions supply date, participant, type (Bulk, Block, Insider or Promoter), shares and positive INR price. Up to 500 rows. Duplicate date, participant, type, quantity and price combinations are rejected. Reported value is derived as shares × price rounded to paise. No automatic deal feed is configured.
- Any rejected row rejects the entire replacement. Accepted data replaces that category for the selected company and listing for this session. It stays separate from the reviewed archive, demo, shared caches and all external services.


## Market comparison

The additional three-year price chart uses the same calendar boundary and seven-day tolerance as other price windows. Excel uses observed close endpoints for price returns and paired adjusted endpoints for the benchmark comparison. Missing paired endpoints remain blank. The visual sample is separate from the full-period calculation.

# Valuation

## What is being valued?

The five-year model estimates a non-financial operating business at the latest annual balance-sheet date. The business pays both lenders and shareholders, so discount its unlevered cash flows at the weighted cost of both types of capital. The result is enterprise value (EV). Convert EV to ordinary equity before dividing by shares. The live quote is a separate observation. A gap to that quote spans dates and is not a return forecast.

All calculations use full INR and whole shares. One ₹ crore is ₹10,000,000. Rates are entered in percentage points and divided by 100 for calculations. A number entered as 10 means 10%. Management guidance, exchange rates and forecasts are never inferred.

## Starting point and inputs

Annual statements, signs and source limitations follow Fundamentals. The model needs at least two revenue years, positive latest revenue, EBIT, earnings, equity, closing shares and calculated FCF, plus non-negative reported debt and cash. Banks, credit companies, insurers and unclassified financial businesses need a sector model. Prefer book value, returns on equity and assets, appropriate earnings and available regulatory disclosures for them. Losses, negative cash flow, foreign currency, unreliable share bases or a short history can block the model. A blocked result says nothing about investment merit.

Operating WC is a proxy for operating working capital. Calculate current assets less cash, other short-term investments and current liabilities, plus current debt including leases. Review other non-operating balances manually. When the fields are incomplete, enter a supported opening amount. Negative operating working capital can be legitimate. Historical FCF is operating cash plus signed capex. This differs from the projected FCFF definition below.

Initial editable percentages are medians of at least two valid observations in the last three revenue years. Review cyclicality, large acquisitions, unusual margins and reinvestment. Growth compares exact annual dates. EBIT margin = EBIT / revenue. Operating profit margin is shown separately. Tax = reported tax / positive pre-tax profit within 0–100%. Depreciation and amortisation (D&A) uses the income line first and a cash flow D&A fallback for this model. Capex is the absolute amount of a non-positive signed purchase flow. D&A, capex and operating WC are divided by revenue. No median is suggested for WACC or terminal growth.

## Discount rate

Enter WACC directly or calculate it. Cost of equity = risk-free rate + equity beta × equity risk premium. Equity weight = market equity / (market equity + debt value). Debt weight = 1 − equity weight. WACC = equity weight × cost of equity + debt weight × pre-tax borrowing rate × (1 − tax rate). Yahoo market capitalisation and fiscal debt are starting references only. Use consistent dates, currency and appropriate market values. Book debt is a proxy. Risk-free rate, premium, beta and cost of borrowing are user assumptions.

## Forecast and equity bridge

1. Each year, multiply prior revenue by 1 + growth. Multiply revenue by EBIT margin to obtain EBIT. Multiply EBIT by tax rate and subtract tax to get NOPAT.
2. Multiply revenue by the D&A, capex and operating WC percentages. Subtract prior WC from current WC. A positive increase ties up cash.
3. FCFF = NOPAT + D&A − capex − increase in operating WC. Discount each year t by multiplying FCFF by 1 / (1 + WACC)ᵗ.
4. Terminal value at year five = FCFF₅ × (1 + terminal growth) / (WACC − terminal growth). WACC must exceed terminal growth and be positive. Year five must generate positive cash. A tiny spread can create a very large and fragile estimate.
5. EV = sum of the five present values + discounted terminal value. Terminal share = discounted terminal value / EV. Equity = EV + excess cash + other non-operating assets − financial debt − applicable non-equity claims. Excess cash excludes cash needed to run operations. Never count investments twice. Include non-controlling interests, preferred stock and other applicable claims. Enter zero only when supported. No missing balance defaults to zero.
6. Divide by annual closing ordinary shares. The page checks subsequent splits. Check later issuances, buybacks, dilution and scope independently. Non-positive EV or equity suppresses the per-share estimate. The sensitivity grid shifts each discount and terminal rate by −1, −0.5, 0, +0.5 and +1 percentage points. Invalid cells are blank.

Guardrails restrict WACC, margin, D&A and capex rates to at most 100%, annual growth to above −100% through 100%, and terminal growth to above −100%. These are software boundaries for a simple stable model. They cannot make an assumption reasonable.

**Independent synthetic check**. With constant sales of 1,000, EBIT of 200, 20% tax, D&A of 50, capex of 60 and unchanged WC, FCFF is 150. At 10% WACC and zero terminal growth, a level perpetuity is worth 1,500. The first five years contribute 568.62 and the discounted terminal contributes 931.38. Add 100 cash and 20 other assets, subtract 200 debt and 10 claims. Equity of 1,410 over 100 shares gives 14.10 per share.

## Comparables

Yahoo industry and exchange filters propose candidates ranked by market capitalisation. Verify industry again, exclude duplicate issuer symbols and require matching sector route, reporting currency, fiscal end, fiscal close date and reported scope label. Unspecified scope cannot establish consolidation. Comparisons use annual history retrospectively. Check business mix, accounting choices and exceptional items. A single peer is a weak reference. The selected company is excluded from peer means and medians.

- P/E = price / positive annual basic EPS with positive profit. Multiply median P/E by target EPS.
- P/B = market cap / positive common book equity. P/S = market cap / positive revenue. Apply peer median to target book or sales then divide by target shares.
- Simple EV = fiscal market cap + total debt − cash. EV / EBITDA and EV / revenue require positive bases and EV. Multiply the peer median by the matching target base, subtract target debt, add cash and divide by shares. This convention omits separate NCI, preferred and investment adjustments on both sides. Check these before relying on comparisons. For example 8× EBITDA of 200 less 100 net debt gives 1,500 equity, or 15 on 100 shares.
- Premium = (company multiple / median − 1) × 100. Negative means discount. A low multiple can reflect risk. Ranking is descending except lower debt and NPA ratios rank first. No average of DCF and peer estimates is calculated.

Further reading includes NYU Stern on [valuation approaches](https://pages.stern.nyu.edu/~adamodar/New_Home_Page/background/valintro.htm), [non-cash working capital](https://pages.stern.nyu.edu/~adamodar/New_Home_Page/valquestions/noncashwc.htm) and [terminal value](https://pages.stern.nyu.edu/~adamodar/New_Home_Page/valquestions/termvalapproaches.htm).

# Health and risk

## What the number means

This is an experimental educational comparison. It is sensitive to the chosen periods and peer set. It is not a credit rating, investment recommendation or probability of future returns. A company can deteriorate from an unusually strong year and still be financially sound. Read the evidence before the total.

The latest annual statements supply the observations. The default benchmark is the median of at least two valid values from the preceding three exact fiscal year ends. This compares a business against its own history rather than imposing one industry average. For each valuation metric, two or more valid matched peers from Peer Comparison in this session take priority. Changing peers can change the score. Scope may be unspecified, so verify comparability. Reopening a session or refreshing annual data can remove the peer selection from the score until Peer Comparison runs again.

| Category | Four equally weighted measures | Preferred direction |
| --- | --- | --- |
| Profitability | ROE, ROCE, operating margin, net profit margin | Higher |
| Financial stability | Debt/equity, interest coverage, current ratio, net debt/EBITDA | Lower debt ratios and higher cover or liquidity |
| Growth | YoY revenue growth, YoY profit growth, three-year revenue CAGR, consistency | Higher |
| Cash flow quality | CFO, calculated free cash flow, CFO/common profit, consistency | Higher |
| Valuation | P/E, P/B, EV/EBITDA, EV/revenue | Lower positive comparable multiples |

See financial formulas for accounting definitions and peer conventions for valuation exclusions. For every available measure give full credit for favourable movement beyond 5% of the absolute reference, half credit within that band and no credit beyond it in the unfavourable direction. A 10% reference has a 9.5%–10.5% band. Non-positive profitability, interest coverage, growth and cash flow measures receive no credit when the comparison exists. An invalid denominator or unavailable measure remains missing.

Three-year revenue CAGR earns full credit above zero, otherwise none when measurable. Growth consistency counts positive year-over-year revenue changes across the latest three fiscal years. Cash consistency counts years of positive operating cash in those three years. Both require all three observations. Three positive years earn full credit, two earn half and fewer earn none.

Each category awards 20 × mean available credit. Require at least half its measures. Overall coverage is scored measures divided by the standard 20. Withhold the total below 80% coverage or if any category is unavailable. Valid totals sum the five categories, rounded to one decimal. A synthetic company with 18 full credits, one half and one zero earns 18.5 × 5 = 92.5. A missing observation is excluded from its category mean and reduces coverage. No historical score series is published because the original data available at each publication date cannot be reconstructed.

| Minimum | Classification |
| --- | --- |
| 80 | Strong |
| 65 | Relatively Strong |
| 50 | Moderate |
| 35 | Below benchmarks |
| 0 | Low benchmark score |

Banks, credit providers, insurers and unclassified companies receive a restricted view. Where reported, compare ROE and ROA, gross and net NPA percentages, capital adequacy, growth and equity multiples. Do not interpret industrial working capital, leverage or CFO as equivalent for these institutions. No overall financial-sector score is produced.

## Risk review

“No credit against benchmark” identifies zero-credit scorecard rows. For positive ROE and ROCE, a decline exceeding 5% of the prior median loses credit. For debt/equity, an increase exceeding 5% of a positive median loses credit. This is a relative change, not a five percentage point cutoff. These comparisons alone do not establish financial distress.

These are independent prompts for further research. They do not change the health total. Thresholds below are analyst-selected defaults, not measured sector norms. Apply business context and read the underlying statements. Unsupported tests say insufficient information. A low flag only concerns that particular screen.

| Screen | Moderate | High |
| --- | --- | --- |
| Industrial current ratio | 1 to below 1.5 | Below 1 |
| Industrial interest cover | 1.5 to below 3 | Below 1.5 or non-positive shareholder equity |
| CFO / common income | 0.6 to below 1 | Below 0.6 |
| Net debt / EBITDA | 2 to below 4 | At least 4 |
| Net margin change, or financial ROA change | −3 to below 0 percentage points | Below −3 points |
| Profit volatility | 20% to below 50% | At least 50% |
| Annual P/E expansion | 15% to below 40% | At least 40% |
| Share count growth | 2% to below 10% | At least 10% |
| Annualised stock volatility | 25% to below 45% | At least 45% |
| Absolute worst historical drawdown | 30% to below 60% | At least 60% |
| Pledged share of promoter stake | 1% to below 20% | At least 20% |
| Promoter ownership | 50% to below 75% | At least 75% |
| Regulation or legal headlines in 90 days | One or two | At least three |

Other supported values are Low. A non-positive equity balance overrides the coverage screen. Profit volatility is the sample standard deviation of three consecutive annual common profits divided by their positive average × 100. Share count growth can reflect a split or bonus. Check the share basis before concluding dilution. Market comparisons use 20 sessions earlier, ownership uses the previous exact quarter, and financial changes compare consecutive years. A regulatory headline count indicates reading priority only. No matches give insufficient information. A headline cannot establish liability or misconduct. The research summary lists high screens and follow-up questions with the actual dates and limitations of the underlying records.

# Data sources

## Public-use status

Review the deployment guide before sharing any data. This is a private local project. The licence for a retrieval library does not grant rights to redistribute the underlying market data.

EquityLens is a local, zero-cost research application. Cache time describes reuse, not currency. All known times use India time. Verify licensing before publication.

The shared evidence record uses annual data, ownership, trading prices, news, events and any current model or peers for the selected listing. Technical Analysis, the optional Overview comparison and reports can request Nifty 50. Report generation makes no AI calls. A matching requested brief can contribute labelled interpretation.

EquityLens Intelligence runs locally by default. Optional Groq Free requires local setup, free-plan confirmation and session opt-in. Raw news, uploads and business prose stay local. A selected question and limited structured evidence including relevant model assumptions can leave this device. Python calculates all financial results. AI is never a financial source.

| Area | Source | Limits and checks |
| --- | --- | --- |
| Listings and market | Yahoo Finance through [yfinance](https://github.com/ranaroussi/yfinance) | NSE .NS and BSE .BO remain separate. Check symbol, exchange, equity type and INR. Three-minute snapshots. Search five minutes, screeners six hours. Delayed and partial candles are possible. |
| Technicals | Yahoo OHLCV and adjusted close, ^NSEI benchmark | Only matched dates. Indicator methodology. No live order book, buyer identities or actual trade direction. |
| Financials | Yahoo annual and quarterly income, balance and cash statements | Six hours by symbol, currency and frequency. Accounting conventions. Unknown scope, short histories and restatements limit comparisons. Some financial companies lack regulatory ratios. |
| Ownership | Optional local TCS filings and optional user inputs | Links and reconciliation. June 2026 missing. Other issuers and bulk, block, promoter and insider records need manual disclosure imports. No inferred trades. |
| News | Yahoo Finance publisher metadata and an optional [Infosys RSS feed](https://www.infosys.com/rss.html) | Up to 40 provider records, a 15-minute feed cache and hourly RSS cache. Cross-check the linked source. The Infosys endpoint was unavailable during testing. |
| Events | Yahoo calendar, historical Yahoo actions and issuer notices | Six-hour provider calendar. [TCS board notice](https://www.tcs.com/content/dam/tcs/pdf/discover-tcs/investor-relations/corporate-actions/2026-27/board-meeting-financial-results-q3-2026-27.pdf) and [AGM](https://www.tcs.com/investor-relations/events/tcs-thirty-first-agm). Only these local notices carry issuer labels. Future dates can change. Provider earnings estimates are separate. A scheduled results meeting does not mean a dividend has been declared. |
| Models | Existing annual records, dated fiscal quotes, classifications and user assumptions | DCF and peers. Historical accounts can be restated and may have been published after the price date. The industry screener sometimes supplies no candidates. |
| Health and risk | Local rules over the above sources | Thresholds and exclusions. No credit rating, advice or probability estimates. |

The Yahoo request adapter pauses new provider requests for two minutes after detecting a rate limit. A page can show unavailable responses until caches expire. Network errors never activate a paid service. Demo mode keeps all modules offline.

## News interpretation

Headlines need a publisher, a timezone-aware publication timestamp and an HTTPS article link. Provider articles must mention a company name, supported alias or ticker as a whole phrase. The dedicated issuer feed is company-specific. The app retains the latest of duplicate normalised titles or article paths. Exact matching can miss abbreviations or confuse ambiguous names. The canonical link may point to a syndicated copy. Only the available short feed excerpt is shown, capped at 20 words. No article body is downloaded. Search examines headline and excerpt. The filters and charts use the same retained records.

The local keyword rules label favourable wording such as wins and growth as Positive, adverse language such as penalties and losses as Negative, and no directional match as Neutral. Questions, qualifying or negating terms and mixed signals trigger Uncertain. The first matching topic is shown, with separate review prompts for each matching event type. The feed can include sectors or several companies. A headline about one company's customer may have different implications for another company. Sparse daily points describe observed records only. The charts do not measure the complete population of news.

Rule matching uses existing Python libraries, keeps text local and exposes its evidence. A general sentiment lexicon can misread finance terms such as falling costs. A finance transformer would require separate weights, memory, inference and licensing review. No model weights were downloaded and no comparative accuracy test was performed. This approach does not infer causality, market direction or a probability of return.

The local calendar supports dated earnings, dividend, ex-dividend, meeting, buyback, split and bonus entries where provided. The Yahoo calendar often returns just earnings or dividend fields. The last two years of positive split factors and dividends from price history can supplement it. No complete exchange-wide board, AGM, buyback or bonus schedule is available. Missing records do not establish absence.

# Research assistant

## Comparing two companies

Ask “Compare TCS with Infosys”. The app recognises built-in names and exchange-qualified tickers. It uses the selected listing when appropriate, defaults other short names to NSE and obtains both annual records through the cached local provider. A 17-row table uses the most recent common year end. Monetary figures retain their reporting currencies. Check scope and currency before comparing. No common year means no comparison. Comparison and scenario responses stay local. They do not add mismatched listings to peer valuation. For WACC questions complete a supported DCF first. Risk priorities sort elevated screens by severity and then by screen order.

The Overview panel and AI Research Assistant share the current listing's session. Ask about profit, borrowing, competition, valuation or risk. A short follow-up such as “Why?” reuses the last topic. Name a directory company or specify its exchange ticker to research it separately. Questions about other issuers and comparisons of two or three companies use local calculations only. Comparisons require a shared fiscal year end. Clear conversation removes that listing's history, summary and answer cache. Reloading the browser can clear the session. The older Research Summary page still provides its rule-based analysis.

## Optional Groq setup

Local analysis works without an account. Keep the key private, including in questions, screenshots and support messages.

1. Check the [Groq console limits](https://console.groq.com/settings/organization/limits) and confirm the account is on Free with no billing. If uncertain or if a payment method or upgrade is requested, keep local mode.
2. Create a key in [Groq API Keys](https://console.groq.com/keys). In VS Code duplicate `.streamlit/secrets.toml.example` as `.streamlit/secrets.toml` in this project. Never edit the example to contain a real key.
3. In the private copy only, enter the key between the empty quotes for GROQ_API_KEY. Set GROQ_FREE_PLAN to true only after confirming the Free plan. Save locally. Matching environment variables take priority. Restart Streamlit as described in README.
4. In Settings opt into sharing selected evidence for the session. Only submit public research questions. Look for the mode on each response. Never enable a paid account. The SDK cannot independently check your billing plan.
5. To disconnect, turn off sharing and remove the key from local configuration. Revoke any exposed key in Groq.

The [supported model list](https://console.groq.com/docs/models) and [Free Plan Limits](https://console.groq.com/docs/rate-limits) listed openai/gpt-oss-20b and openai/gpt-oss-120b at review. The default is 20B. Only these configurable IDs are enabled. Availability depends on your account. Local defaults allow two requests per minute and twenty daily per browser session, including failed calls. Lower them in the private configuration. Provider limits apply across sessions. A quota or payment response stops calls for that session day. Timeout is 15 seconds with no automatic retries or alternative provider. Check configuration and plan if responses fall back to local mode.

## How to read answers

The panel header indicates whether Groq can be used. Each answer has its own source label. Groq supplies the conditional explanation and filing check. Calculations remain local. The assistant requests strict structured output and validates the returned text. Rejected replies, unsupported questions and private evidence stay in local mode. Check the reason next to the answer or the panel header. New browser sessions require sharing consent in Settings.

Python selects annual statement values, calculated ratios, trading observations, linked news and risk screens. Financial data retains its original reporting currency. The app sends only selected short evidence sections and the current question to Groq after opt-in. Conversation history, article text, raw filings and business prose stay local. Manual ownership makes the entire request local. Do not paste private text into a question. Topic matching can miss synonyms. Generated commentary is limited to a conditional explanation and filing check tied to an existing section. The app rejects numeric AI commentary, unsupported focus headings and unsafe output patterns. Treat hypotheses as questions to verify. Filters cannot guarantee correctness.

Use Generate AI Research Summary for the structured briefing. Repeating a request with unchanged evidence can reuse the session result. Changed statements, timestamps, news, peer selections, holdings or model inputs change the evidence fingerprint. Earlier messages retain their dates.

## Example stress tests

Ask “What if revenue falls 10%?” or “What if operating margins improve by 2 percentage points?” Change one driver at a time. Sales and debt change proportionally, operating margin and borrowing costs change in percentage points. Interest uses closing debt as a full-year repricing proxy. Capex changes the absolute spending amount while operating cash stays fixed. For WACC, terminal growth or forecast sales growth, complete Valuation first. A from/to question uses both hypothetical rates on the same saved base. Python reruns the five-year model on copies. Relative change uses a positive starting value only. Missing inputs, unsuitable sectors and invalid rates suppress the result. These scenarios do not predict returns.

# Research reports

Select the correct NSE or BSE listing in connected mode. Check its name, quote date, annual period and statement currency. Open Valuation to review the model and Peer Comparison to choose comparable listings. Those steps are optional. Refreshing the annual base can invalidate the selection. Reopen the corresponding pages to update it.

Open Research Reports from the sidebar. Select Generate both reports. Use Download PDF Research Report or Download Excel Dashboard. Both use the same snapshot and generation time. No external AI request is made. Only an explicitly generated summary matching the current evidence can contribute an AI interpretation. Otherwise the report provides local analysis. A new request can reflect updated provider records. Keep downloads private, especially when they include manual holdings. Downloads are created in memory for the current session.

## Reading the PDF

The A4 report includes annual results, ratios, market information, ownership, risk screens, matched peers, model details when available, headlines and sources. Page count depends on evidence. Missing sections can be shortened. Price and share-trading measures use INR. Accounts can use other currencies. Follow source links and check original filings. Several provider fields lack scope or a publication date. The Windows renderer uses a local rupee-capable font. If PDF generation fails, check Segoe UI or Arial availability. A DejaVu Sans fallback is supported on Linux.

## Using the workbook

Each tab prints on one A4 landscape page. Use the five links across the top to move between views. The print area ends at AO44. Hidden columns starting at AP hold compact chart points, lookup values and scenario calculations. There are no other worksheets. Use the app for full statements, model assumptions and source reconciliation.

| Dashboard | How to read it |
| --- | --- |
| Company Overview | The annual cards follow the fiscal selector on Financial Performance. The market chart follows Market Analysis. Health, ownership, the quote and valuation retain their own dates. Net profit is attributable to shareholders. |
| Financial Performance | Select B13 to change the annual cards and their exact prior-year comparisons on both financial pages. Charts, sparklines and interpretation retain the available history or latest fiscal base. PAT can include minority interests. Financial companies use sector measures where available. |
| Market Analysis | Select B13 to change the price and volume charts. They use up to 30 evenly sampled sessions including both endpoints. Returns use actual closes. The separate adjusted stock and Nifty comparison uses up to 253 common observations with identical endpoints. Dividend treatment can differ. Volatility uses 20 adjusted log returns annualised by √252. |
| Valuation & Peers | When a valid model exists, edit WACC in P14 and terminal growth in V14 as percentages. The centre V20, intrinsic value, gap, comparison chart and overview update together. B40 selects a matched peer for the two comparison charts when multiple peers qualify. The peer estimate uses the eligible median. With no peers, historical issuer results provide context. |
| Risk & Insights | Read ownership at the disclosed filing date. Promoter, public and other form the distribution. FPI and DII can overlap public holdings. Filing intervals can be irregular. Tone counts reflect keyword rules. Interpretation uses a current validated AI summary when available, otherwise local analysis. Commentary stays fixed after edits. |

## Reading the figures

Annual rupee amounts use crore. Other statement currencies use millions. EPS uses reporting currency per share. Market data uses INR. Parentheses indicate negatives. A dash indicates unavailable or unsuitable evidence. Colours and arrows describe direction or screening outcomes. Health uses five categories of up to 20 points each, subject to coverage and sector checks. A weak historical comparison alone does not imply distress.

An eligible scenario discounts five Python-computed FCFF values and a growing perpetuity. WACC must be positive, at most 100% and above terminal growth, which must exceed −100%. Non-positive enterprise or equity values withhold the estimate.
