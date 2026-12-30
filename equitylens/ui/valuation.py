"""Interactive annual FCFF and peer workspaces."""

import pandas as pd
import streamlit as st

from equitylens.analytics import valuation as model, peers
from equitylens.analytics.statements import normalize
from equitylens.data import provider, statements
from equitylens.data.directory import SYMBOL
from equitylens.data.market import number
from equitylens.data.peers import suggestions
from equitylens.ui.formatting import money
from equitylens.ui.research import cards, bars, value

CR = 10_000_000


def annual(data):
    raw = statements.fetch(data, "yearly")
    st.session_state["reporting_unit_" + data.symbol + "_yearly"] = raw.currency
    return normalize(raw, data.info, data.daily)


def report(book):
    if not book.dates:
        st.info("Annual statements unavailable. " + " ".join(book.issues))
        return False
    st.caption(f"Yahoo Finance annual statements · Through {book.dates[-1]:%d %b %Y} · {book.unit} · "
               f"{book.sector} · Scope {book.basis} · Retrieved {book.source.fetched:%d %b %Y %H:%M} IST")
    if book.issues:
        with st.expander("Data limitations"):
            for issue in book.issues:
                st.caption(issue)
    return True


def scaled(frame, scale):
    copy = frame.copy()
    for key in frame:
        if "%" not in key and key not in ("Year", "FY", "Discount factor"):
            copy[key] = pd.to_numeric(copy[key])/scale
    return copy


def assumptions(data, book, frame):
    day = book.dates[-1]
    row = book.rows[day]
    prefix = f"model_{data.symbol}_{day.date()}"
    store = st.session_state.setdefault(prefix, {})
    if st.button("Reset assumptions", key=prefix + "_reset"):
        store.clear()
        st.session_state.pop("dcf_" + data.symbol, None)
        st.session_state[prefix + "_rev"] = st.session_state.get(prefix + "_rev", 0) + 1
    revision = st.session_state.get(prefix + "_rev", 0)

    def field(key, label, default=None):
        initial = store.get(key, default)
        val = st.number_input(label, value=float(initial) if initial is not None else None,
                              placeholder="Required", format="%.3f", step=.25, key=f"v_{prefix}_{revision}_{key}")
        store[key] = val
        return val

    guesses = model.suggestions(frame)
    params = {}
    st.caption("Editable rates in % · Initial figures are medians of at least two observations among the last three "
               "revenue years. Review each input. WACC and terminal growth are user assumptions.")
    for i, col in enumerate(st.columns(3)):
        with col:
            for key in list(guesses)[i::3]:
                params[key] = field(key, model.RATES[key], guesses[key])
    params["terminal"] = field("terminal", "Terminal growth %")
    method = st.radio("Discount rate", ["Manual WACC", "Calculate WACC"], horizontal=True,
                      index=store.get("mode", 0), key=f"method_{prefix}_{revision}")
    store["mode"] = int(method == "Calculate WACC")
    if method == "Manual WACC":
        params["wacc"] = field("wacc", "WACC %")
    else:
        cap = number(data.info.get("marketCap"), positive=True)
        st.caption("Initial equity is Yahoo market cap at the profile retrieval above. Initial debt is fiscal book debt "
                   "as a proxy. Edit both in ₹ crore on a common valuation date. Tax uses the rate above.")
        a, b, c = st.columns(3)
        with a:
            rf = field("rf", "Risk-free rate %")
            erp = field("erp", "Equity risk premium %")
        with b:
            beta = field("beta", "Equity beta")
            borrowing = field("cost", "Pre-tax cost of debt %")
        with c:
            equity = field("equity", "Market equity · ₹ Cr", cap/CR if cap else None)
            debt = field("weight_debt", "Debt value · ₹ Cr", row["debt"]/CR)
        try:
            cost = model.cost_of_capital(rf, beta, erp, borrowing, params["tax"], equity, debt)
            params["wacc"] = cost["WACC"]
            cards("Cost of capital", {k: value(v, "%") for k, v in cost.items()})
        except ValueError as exc:
            st.caption(str(exc))
            params["wacc"] = None
    st.markdown("#### Equity bridge · ₹ crore")
    st.caption(f"Reported cash · ₹ Cr {value(row['cash']/CR)} · Short-term investments · ₹ Cr "
               f"{value(row.get('liquid_investments')/CR if 'liquid_investments' in row else None)} · "
               f"Financial debt · ₹ Cr {value(row['debt']/CR)} · Closing shares {value(row['shares'], '', 0)}. "
               "Exclude operating cash. Include investments only once. Claims start at disclosed minority interest "
               "when available. Check preferred stock and other claims. Enter zero only if justified.")
    a, b = st.columns(2)
    with a:
        cash = field("cash", "Excess cash")
        assets = field("assets", "Other non-operating assets")
    with b:
        claims = field("claims", "Total non-equity claims", row["minority"]/CR if "minority" in row else None)
        wc = model.operating_capital(row)
        opening = field("opening", "Opening operating WC", wc/CR if wc is not None else None)
    model.require([cash, assets, claims, opening])
    if cash*CR > row["cash"] + .01:
        raise ValueError("Excess cash cannot exceed reported cash.")
    if claims*CR < row.get("minority", 0) - .01:
        raise ValueError("Claims must include reported non-controlling interests.")
    if data.daily.empty or "Stock Splits" not in data.daily or data.daily.index[0].date() > day.date():
        raise ValueError("Share basis cannot be checked against split history.")
    if data.daily.loc[data.daily.index.date > day.date(), "Stock Splits"].ne(0).any():
        raise ValueError("A later split or missing split information prevents a comparable share basis.")
    return params | dict(revenue=row["revenue"], cash=cash*CR, assets=assets*CR, claims=claims*CR,
                         debt=row["debt"], shares=row["shares"], opening_wc=opening*CR)


@st.fragment
def render(data):
    book = annual(data)
    key = "dcf_" + data.symbol
    st.session_state.pop(key, None)
    st.session_state.pop("model_inputs_" + data.symbol, None)
    if not report(book):
        return
    st.subheader("Discounted cash flow")
    reason = model.eligibility(book)
    if reason:
        st.info(reason)
    if not book.industrial:
        return
    frame = model.history(book)
    if frame.empty:
        return
    details = st.expander("Historical drivers and free cash flow", on_change="rerun")
    if details.open:
        past = scaled(frame, book.scale)
        past["FY"] = past.FY.dt.strftime("%d %b %Y")
        details.dataframe(past, hide_index=True, width="stretch")
        with details:
            bars(past, "FY", ["Revenue", "FCF"], f"Annual amounts · {book.unit}", "past_flow")
        details.caption("Historical FCF is operating cash less capex. Projected FCFF is cash available before debt service. "
                   "Operating WC removes cash, short-term investments and current financing from working capital.")
    if reason:
        return
    try:
        inputs = assumptions(data, book, frame)
        result = model.dcf(**inputs)
    except ValueError as exc:
        st.info(str(exc))
        return
    day = book.dates[-1]
    st.session_state[key] = (day, book.source.fetched, result["price"], inputs["wacc"], inputs["terminal"])
    st.session_state["model_inputs_" + data.symbol] = (day, book.source.fetched, inputs.copy())
    quote = data.quote().get("price")
    upside = 100*(result["price"]/quote-1) if quote else None
    cards("Five-year DCF · Educational estimate", {
        "Latest price": money(quote), "Intrinsic / share": money(result["price"]), "Implied gap": value(upside, "%"),
        "Enterprise · ₹ Cr": value(result["enterprise"]/CR), "Equity · ₹ Cr": value(result["equity"]/CR),
        "Terminal share": value(result["contribution"], "%")},
        f"Fiscal base {day.date()} · Closing shares · Latest quote comparison spans different dates. "
        "Projections use constant rates. No return is guaranteed.")
    st.caption(f"₹ Cr · PV of explicit FCFF {value(result['pv']/CR)} · Terminal value {value(result['terminal']/CR)} · "
               f"Discounted terminal value {value(result['pv_terminal']/CR)}")
    forecast = scaled(result["forecast"], CR)
    st.caption("Five forecast years · ₹ crore except discount factors")
    st.dataframe(forecast.round({k: 2 for k in forecast if k not in ("Discount factor", "Year")}), hide_index=True, width="stretch")
    bars(forecast, "Year", ["EBIT", "NOPAT", "FCFF"], "Projected operations · ₹ crore", "projected")
    st.markdown("#### Intrinsic value per share · ₹")
    st.caption("Rows are WACC %. Columns are terminal growth %. Blank cells are invalid combinations.")
    table = model.sensitivity(inputs)
    import plotly.graph_objects as go
    from equitylens.ui.research import plot
    heat = go.Figure(go.Heatmap(x=table.columns, y=table.index, z=table.values,
                               colorscale=["#243455", "#5146a2", "#0b966f"], showscale=False,
                               texttemplate="%{z:,.1f}", hoverongaps=False,
                               hovertemplate="Growth %{x}% · WACC %{y}% · ₹%{z:,.2f}<extra></extra>"))
    heat.update_xaxes(title="Terminal growth (%)", tickvals=table.columns)
    heat.update_yaxes(title="WACC (%)", tickvals=table.index, autorange="reversed")
    plot(heat, "Sensitivity · INR per share", "valuation_heat", height=365)
    table.columns = [f"{g:.3f}%" for g in table]
    st.dataframe(table.style.format("{:,.2f}", na_rep="—"), width="stretch")


def render_peers(data, names):
    book = annual(data)
    if not report(book):
        return
    symbol = data.symbol
    day = book.dates[-1]
    industry = data.info.get("industry")
    choices, issue = suggestions(symbol, industry)
    if issue:
        st.caption(issue)
    st.subheader("Peer comparison")
    st.caption(f"Yahoo industry · {industry or 'Unavailable'} · Suggestions ranked by market cap. "
               "Choose up to six. Enter an exchange ticker for additional peers.")
    options = list(dict.fromkeys(choices + [s for s in names if s != symbol]))
    state_key = "peers_" + symbol
    chosen = st.multiselect("Peer listings", options, default=st.session_state.get(state_key, choices[:6]),
                            key="pick_" + symbol, accept_new_options=True, max_selections=6)
    st.session_state[state_key] = chosen
    target = peers.metrics(book, day)
    st.session_state.pop("matches_" + symbol, None)
    st.session_state.pop("peer_table_" + symbol, None)
    eligible = []
    details = {symbol: target}
    seen = {symbol.split(".")[0]}
    for selection in chosen:
        code = selection.upper().strip()
        if not SYMBOL.fullmatch(code) or code.split(".")[0] in seen:
            st.caption("Skipped an invalid or duplicate listing.")
            continue
        seen.add(code.split(".")[0])
        with st.spinner(f"Checking {code}…"):
            candidate = provider.snapshot(code)
            other = annual(candidate)
        reason = peers.comparable(book, other, day, industry, candidate.info.get("industry"))
        if reason:
            st.warning(f"{code} excluded · {reason}.")
            continue
        matched = peers.metrics(other, day)
        details[code] = matched | {"Issuer": candidate.info.get("longName") or code}
        eligible.append(matched)
        st.caption(f"{code} · {candidate.info.get('longName', '')} · Annual retrieval {other.source.fetched:%d %b %Y %H:%M} IST")
    st.caption(f"Fiscal comparison · {day.date()} · {book.origins.get((day,'price'), 'Close unavailable')} · "
               f"Amounts in {book.unit}. Growth, returns, yields and margins are %. Remaining ratios are multiples. "
               "Unspecified scope cannot confirm consolidation. No current quotes enter the historical multiples.")
    table = pd.DataFrame(details).T.rename_axis("Ticker").reset_index().dropna(axis=1, how="all")
    st.dataframe(table, width="stretch", hide_index=True)
    if not eligible:
        st.info("No matched peers. Try other listings with comparable year ends, industry, currency and fiscal prices.")
        return
    st.session_state["matches_" + symbol] = (day, book.source.fetched, eligible)
    st.session_state["peer_table_" + symbol] = (
        day, book.source.fetched, {k: v for k, v in details.items() if k != symbol})
    st.markdown("#### Relative valuation")
    result = peers.comparison(book.rows[day], target, eligible)
    st.dataframe(pd.DataFrame(result), width="stretch", hide_index=True)
    st.caption("Peer median × selected base. Simple EV less net debt gives equity. Premium compares the company multiple "
               "with the median. Single-peer observations are indicative. DCF remains separate.")
    labels = [k for k in table if k != "Ticker" and table[k].notna().sum() >= 2]
    if labels:
        metric = st.selectbox("Compare and rank", labels, index=labels.index("ROE") if "ROE" in labels else 0)
        ranked = table[["Ticker", metric]].dropna().sort_values(metric, ascending=metric in peers.LOWER)
        bars(ranked, "Ticker", [metric], "Ranked comparison", "peer_plot")
        st.dataframe(ranked.reset_index(drop=True).assign(Rank=ranked[metric].rank(method="min", ascending=metric in peers.LOWER).to_list()),
                     hide_index=True)
    for k in ("ROE", "ROCE", "Profit growth", "Interest coverage", "Debt / equity", "ROA"):
        if k in labels and target.get(k) is not None:
            diff = target[k] - table[k].iloc[1:].median()
            if abs(diff) > .005:
                label = "Relative strength" if (diff > 0) != (k in peers.LOWER) else "Review"
                st.caption(f"{label} · {k} {diff:+.2f} {'×' if k in ('Interest coverage','Debt / equity') else 'pp'} vs peer median.")
