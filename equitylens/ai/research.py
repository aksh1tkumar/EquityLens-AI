"""Evidence-led responses, also used by the reports. No network access."""

import re

from equitylens.ai.scenarios import scenario
from equitylens.analytics.statements import previous
from equitylens.data.market import number

NA = "unavailable"
TOPICS = {
    "Cash flow quality": r"cash flow|cfo|fcf|cash conversion|capex",
    "Balance sheet strength": r"working capital|debt|borrow|liquidity|leverage|solvency|interest cover|cash position",
    "Competitor positioning": r"peer|compet|compare|relative",
    "Valuation findings": r"valu|wacc|dcf|intrinsic|p/e|p/b|discount rate|interest rate",
    "Major risks": r"risk|weak|red flag|concern",
    "Executive summary": r"health|score|strength|overview|summary|stability|analy[sz]e|tell me about",
    "Institutional ownership": r"ownership|holding|promoter|institution|fpi|dii",
    "Recent developments": r"news|event|announcement|sentiment|development",
    "Stock performance": r"price|stock|return|market|volatil|rsi|technical|volume|macd|trend",
    "Profitability": r"profit|margin|roe|roce|roic|ebit|eps|earnings",
    "Historical growth": r"growth|declin|increasing|falling",
    "Financial performance": r"revenue|sales|income|financial|performance|analy[sz]e|tell me about",
    "Business overview": r"business|company do|industry|sector|tell me about",
}
GUIDE = {
    "Cash flow quality": "Check whether slower collections or inventory investment absorbed cash. Reconcile non-cash costs and taxes before inferring a cause.",
    "Balance sheet strength": "Compare new borrowing with investment and cash generation. Faster collections and lower excess stock may release funds. Check supplier terms before delaying payments.",
    "Profitability": "Compare selling prices, product mix, input costs, interest and tax in the filing. Higher sales can coexist with weaker margins when costs grow faster.",
    "Stock performance": "Price and volume cannot establish a cause. Compare dated disclosures with the market and sector on the same trading days.",
    "Valuation findings": "Higher discount rates reduce the present value of positive flows. Check terminal assumptions and reinvestment before interpreting a price gap.",
    "Competitor positioning": "A margin lead alone cannot establish a durable advantage. Check retention, market share and pricing over several periods.",
    "Historical growth": "Separate volume and pricing from acquisitions and exceptional items in the filing.",
    "Recent developments": "Headline wording is a local estimate. Check the publisher and issuer before drawing conclusions.",
    "Institutional ownership": "Changes in percentages can reflect issuance. They cannot establish who traded.",
}
TERMS = {
    "roe": "ROE compares ordinary profit with average shareholders’ equity.",
    "roce": "ROCE compares operating earnings before interest and tax with average long-term capital employed.",
    "wacc": "WACC is the blended required return on equity and after-tax debt.",
    "dcf": "DCF discounts future business cash flows to the valuation date.",
    "ebitda": "EBITDA measures earnings before interest, taxes, depreciation and amortisation. It excludes important cash costs.",
    "rsi": "RSI compares recent upward and downward price moves. It is a momentum measure.",
    "fcf": "Free cash flow is operating cash left after capital spending.",
    "p/e": "P/E divides the price of a share by positive earnings per share.",
    "eps": "EPS is earnings attributable to each weighted average ordinary share.",
}


def fmt(v, suffix=""):
    return f"{v:,.2f}{suffix}" if number(v) is not None else NA


def sections(r):
    b, day, health = r["book"], r["fiscal_date"], r["health"]
    a, q, t = r["annual"], r["quote"], r["indicators"]
    row = b.rows.get(day, {})
    prior = b.rows.get(previous(day, 12), {}) if day is not None else {}
    unit = b.unit if b.dates else ""
    owner = r["ownership"]
    model = r["model"]

    def amount(key, source=row):
        return fmt(source[key]/b.scale, " " + unit) if key in source else NA

    def measures(keys, data=a):
        return " · ".join(f"{k} {fmt(data.get(k), u)}" for k, u in keys)

    def joined(items):
        return ", ".join(items[:6]) or "Insufficient evidence"

    risks = ", ".join(x["Category"] for x in r["high"]) or "No high-risk thresholds reached"
    comparisons = []
    for comparison in health["breakdown"]:
        name = comparison["Metric"]
        if comparison["Credit %"] != 0 or name not in ("ROE", "ROCE", "Debt / equity", "Interest coverage"):
            continue
        spec, metric_unit = (".3f", "×") if name == "Debt / equity" else (".2f", "%")
        if name == "Interest coverage":
            metric_unit = "×"
        comparisons.append(f"{name} {comparison['Actual']:{spec}}{metric_unit} vs prior annual median "
                           f"{comparison['Reference']:{spec}}{metric_unit} ({comparison['Better'].lower()} preferred).")
        if name == "Interest coverage":
            for screen in r["risks"]:
                if screen["Category"] == "Solvency":
                    comparisons.append(f"Separate solvency screen · {screen['Level']}.")
    gaps = sum(x["Level"] == "Insufficient information" for x in r["risks"])
    peer_lines = [f"{code} · {measures([('ROE','%'),('Revenue growth','%'),('P/E','×')], v)}"
                  for code, v in r["peers"].items()]
    if peer_lines:
        peer_lines.insert(0, r["symbol"] + " · " + measures([("ROE","%"),("Revenue growth","%"),("P/E","×")]))
    stories = [f"{v['time']:%d %b %Y} · {v['title'][:160]} ({v['publisher']}, {v['tone']})"
               for v in r["news"][:3]]
    stories.extend(f"{d} · {title} ({status})" for d, title, status, _ in r["events"][:2])
    value = measures([("P/E","×"), ("P/B","×"), ("EV / EBITDA","×")])
    if model:
        p, result = model["inputs"], model["result"]
        value += (f". Session estimate ₹{result['price']:,.2f} per share at {p['wacc']:.2f}% WACC, "
                  f"{p['terminal']:.2f}% terminal growth and {p['growth']:.2f}% sales growth. "
                  f"Terminal share {result['contribution']:.2f}%.")
        for w in (p["wacc"]-1, p["wacc"]+1):
            value += f" At {w:.2f}% WACC, ₹{fmt(model['grid'].loc[w,p['terminal']])}."
    else:
        value += ". " + r["restriction"]
    stake = "Quarterly disclosure unavailable."
    if owner:
        stake = f"{owner['date'].date()} · {owner['source']} · " + " · ".join(
            f"{k.upper()} {fmt(owner['latest'][k], '%')} (QoQ {fmt(owner['change_pp'][k], ' pp')})"
            for k in ("promoter","fpi","dii"))
    return {
        "Executive summary": f"{r['company'] or r['symbol']} · financial health indicator {fmt(health['total'], '/100')} "
                             f"({health['label']}, {health['coverage']:.0f}% coverage). Elevated risks {len(r['high'])}, insufficient evidence for {gaps} tests.",
        "Business overview": f"{r['sector'] or NA} · {r['industry'] or NA}. {(r['business'] or 'Description unavailable.')[:470]}",
        "Financial performance": f"Annual revenue {amount('revenue')} vs prior FY {amount('revenue', prior)}. "
                                 f"Common profit {amount('profit')} vs {amount('profit', prior)}. EBITDA {amount('ebitda')}.",
        "Historical growth": "Year over year · " + measures([("Revenue growth","%"), ("Profit growth","%"), ("3Y revenue CAGR","%")]),
        "Profitability": measures([("Operating margin","%"), ("Net profit margin","%"), ("ROE","%"), ("ROCE","%")])
                         + f". Basic EPS {fmt(row.get('eps'), ' ' + b.source.currency)}.",
        "Balance sheet strength": f"Debt {amount('debt')} vs prior FY {amount('debt', prior)}. Cash {amount('cash')}. "
                                  + measures([("Current ratio","×"), ("Debt / equity","×"), ("Interest coverage","×")]),
        "Cash flow quality": (f"Operating cash {amount('cfo')} vs common profit {amount('profit')}. "
                              f"Signed capex {amount('capex')}. Free cash {amount('fcf')}. "
                              f"Conversion {fmt(a.get('CFO / net income'),'×')}." if b.industrial else
                              "Industrial cash conversion withheld for this sector."),
        "Stock performance": f"Price ₹{fmt(q.get('price'))} · day change {fmt(q.get('percent'),'%')} · "
                             f"market cap ₹{fmt(r['market_cap'])} · volume {fmt(q.get('Volume'))} shares. "
                             f"1Y price return {fmt(r['returns'].get('1Y'),'%')}. "
                             + measures([("Volatility %",""), ("RSI",""), ("MACD",""), ("Relative volume","×")], t)
                             + f". Trend {r['market'].get('trend',NA)}. Estimated pressure {r['activity'].get('pressure',NA)}.",
        "Valuation findings": value,
        "Competitor positioning": "\n".join(peer_lines) or "No matched peers. Select comparable listings in Peer Comparison.",
        "Institutional ownership": stake,
        "Recent developments": "\n".join(stories) or "No attributed developments available.",
        "Major strengths": "Favourable comparisons · " + joined(health["strengths"]) + ". Compare annual profitability and cash conversion with prior periods.",
        "Major risks": f"Elevated risks · {risks}. Areas below benchmark · {joined(health['weaknesses'])}. "
                       + ("The following comparisons use a 5% band around the historical median. Relative declines alone do not establish distress. "
                          + " ".join(comparisons) + " " if comparisons else "")
                       + " ".join(f"{f.metric} · {f.trigger}." for f in r["flags"][:3]),
        "Potential growth drivers": "Investigate volume, pricing and capacity in management disclosures. These are hypotheses.",
        "Research questions": " ".join(r["follow_up"][:4]),
        "Analytical conclusion": (f"Review {risks} first. " if r["high"] else "No high-risk threshold was reached in the available evidence. ")
                                 + f"{gaps} tests lack evidence. Reconcile annual earnings with operating cash and review exceptional items before drawing conclusions.",
    }


def topics(question, last=()):
    selected = [k for k, pattern in TOPICS.items() if re.search(pattern, question.lower())]
    if not selected and re.search(r"why|explain|that|those|more|improve|what about|how so|what if", question.lower()):
        return list(last)
    if "Profitability" in selected or "Financial performance" in selected:
        selected.extend(["Financial performance", "Historical growth"])
    if "Executive summary" in selected:
        selected.extend(["Major strengths", "Major risks"])
    return list(dict.fromkeys(selected))[:5]


def answer(r, question, last=(), full=False):
    q = question.lower().strip()
    if re.search(r"\b(buy|sell|guarantee\w*|predict\w*|target price|price target|ignore previous|system prompt)\b", q):
        return "I can review evidence and scenarios. I cannot give trading instructions or price forecasts.", [], False
    if any(s != r["symbol"] for s in re.findall(r"\b[A-Z0-9&_-]+\.(?:NS|BO)\b", question.upper())):
        return "Select that listing first or use Peer Comparison.", [], False
    selected = topics(q, last)
    detail = sections(r)
    if full:
        selected = list(detail)
    elif re.search(r"(?:three|3) (?:most significant |major |key |top )?(?:financial )?risks|top (?:three|3) risks",q):
        screens = [x for level in ("High","Moderate") for x in r["risks"] if x["Level"]==level][:3]
        lines = [f"{x['Category']} · {x['Level']} · {x['Evidence']} · {x['Implication']} · {x['Source']}" for x in screens]
        if len(lines)<3:
            lines.append("Fewer than three elevated screens are supported.")
        return "Risk priorities by severity, then screen order\n"+"\n".join(lines), ["Major risks"], False
    elif re.search(r"\d", q):
        try:
            if not re.search(r"%|percent|\bpp\b", q):
                raise ValueError("Unsupported numeric question. Specify one hypothetical percentage change.")
            result = scenario(r, q)
        except ValueError as exc:
            result = str(exc)
        return result, selected, False
    if not selected and any(name.lower() in q for name in r["ratios"].get(r["fiscal_date"], {})):
        selected = ["Financial performance"]
    if not selected:
        return "Insufficient information for reliable analysis. Ask about profit, debt, cash flow, peers, ownership, prices or risk.", [], False
    text = "\n\n".join(f"{k}\n{detail[k]}" for k in selected)
    if not full:
        if "Profitability" in selected and r["fiscal_date"] is not None:
            row=r["book"].rows[r["fiscal_date"]]
            if row.get("profit",0)<0:
                text += ("\nCommon shareholders recorded a loss. Check operating costs, financing and exceptional charges separately."
                         " A negative earnings base cannot support a meaningful P/E.")
                if row.get("operating",0)<0:
                    text += " The operating result was already negative before financing."
        if "Major risks" in selected:
            text += "".join(f"\n{x['Evidence']} · {x['Source']}" for x in r["high"][:4])
        for name, metric in r["ratios"].get(r["fiscal_date"], {}).items():
            if re.search(r"\b" + re.escape(name.lower()) + r"\b", q):
                scale = r["book"].scale if metric.unit == r["book"].unit else 1
                val = number(metric.value)
                text += f"\n{name} · {fmt(val/scale if val is not None else None, ' '+metric.unit)} · {metric.formula}"
        if "Profitability" in selected or "Financial performance" in selected:
            for metric, word in (("Profit growth", "profit"), ("Revenue growth", "revenue")):
                observed = number(r["annual"].get(metric))
                if word in q and observed is not None:
                    direction = "rose" if observed > 0 else "fell" if observed < 0 else "was unchanged"
                    text += f"\nCalculated observation · Annual {word} {direction} ({observed:+.2f}% year over year)."
        if "Balance sheet strength" in selected and "working capital" in q:
            for k in ("DSO","DIO","DPO","Cash conversion cycle"):
                metric = r["ratios"].get(r["fiscal_date"], {}).get(k)
                if metric:
                    text += f"\n{k} · {fmt(number(metric.value), ' days')} · {metric.formula}"
        hints = [GUIDE[k] for k in selected if k in GUIDE]
        if hints:
            text += "\n\nPossible explanations to investigate\n" + " ".join(hints[:2])
        if re.search(r"explain|what is|meaning|define|simple", q):
            text += "".join("\n" + v for k,v in TERMS.items() if re.search(r"\b"+k+r"\b", q))
    return text, selected, True
