"""Shared PDF assumption labels and the optional local valuation smoke check."""

from equitylens.analytics import valuation

INPUTS = [("growth","Revenue growth"), ("margin","EBIT margin"), ("tax","Tax rate"),
          ("da","D&A / revenue"), ("capex","Capex / revenue"), ("wc","Operating WC / revenue"),
          ("wacc","WACC"), ("terminal","Terminal growth"), ("debt","Financial debt"),
          ("cash","Excess cash"), ("assets","Other assets"), ("claims","Non-equity claims"),
          ("shares","Closing shares"), ("opening_wc","Opening operating WC"), ("revenue","Base revenue"),
          ("price","Latest quote")]


def model_base(r):
    if r["model"]:
        return dict(r["model"]["inputs"]), ""
    book = r["book"]
    reason = valuation.eligibility(book)
    if reason:
        return {}, reason
    bars = r["data"].daily
    day = book.dates[-1]
    if (bars.empty or "Stock Splits" not in bars or bars.index[0].date() > day.date()
            or bars.loc[bars.index.date > day.date(), "Stock Splits"].ne(0).any()):
        return {}, "Share basis requires review. Check history and subsequent splits."
    row = book.rows[day]
    return valuation.suggestions(valuation.history(book)) | dict(
        revenue=row["revenue"], debt=row["debt"], shares=row["shares"],
        opening_wc=valuation.operating_capital(row), claims=row.get("minority")), ""
