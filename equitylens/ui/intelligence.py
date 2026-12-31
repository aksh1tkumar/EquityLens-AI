"""Two views into the same company conversation."""

from equitylens.ui.preferences import presentation_locked
import streamlit as st

from equitylens.ai.assistant import Config, LOCAL, config, conversation, respond
from equitylens.ui.evidence import collect


def display(item):
    st.markdown(f"**{item['mode']}** · {item['time']:%d %b %Y %H:%M IST}")
    if item["status"]:
        st.info(item["status"])
    for block in item["text"].split("\n\n"):
        head, sep, body = block.partition("\n")
        if sep and head.replace(" ", "").isalpha():
            st.markdown("**" + head + "**")
            st.text(body)
        else:
            st.text(block)
    if item.get("comparison"):
        st.dataframe(item["comparison"], hide_index=True, width="stretch")
    with st.expander("Sources and copy response"):
        st.text("\n".join(item["refs"]))
        st.caption("Use the copy icon in the upper right.")
        st.code(item["text"] + "\n\n" + "\n".join(item["refs"]), language=None, wrap_lines=True)


@st.fragment
def panel(data, name, compact=False):
    cfg = Config(reason="Offline presentation") if presentation_locked() else config()
    online = bool(cfg.key and st.session_state.get("ai_allowed"))
    with st.container(key="intelligence"):
        st.markdown("#### EquityLens Intelligence")
        st.caption(("Groq enabled · free plan" if online else LOCAL + " active") +
                   " · " + (data.symbol if data else "Offline demo"))
        if not online:
            st.caption(cfg.reason or "Groq sharing is off. Enable it in Settings for this session.")
        if data is None:
            st.info("Company questions require a verified listing in a connected private session.")
            return
        if not data.info.get("financialCurrency") and data.daily.empty:
            st.info("Financial data unavailable. Refresh this listing.")
            return
        if not compact:
            st.caption("Try “Compare TCS and Infosys” or ask about annual results and risk. For scenarios, change one driver at a time. "
                       "Use Valuation first for WACC and growth. Avoid private information.")
            if cfg.key:
                st.caption("Sharing is controlled in Settings. Calculations always run locally.")
        symbol = data.symbol
        with st.container(horizontal=True):
            for question in ("Is it financially healthy?", "Why did profit change?", "What are the risks?",
                             "What if revenue falls 10%?"):
                if st.button(question, key=f"suggest_{symbol}_{question}", type="tertiary"):
                    st.session_state["pending_" + symbol] = question
        full = st.button("Generate AI Research Summary", icon=":material/auto_awesome:", width="stretch")
        clear = st.button("Clear conversation", icon=":material/delete_sweep:", key="clear_" + symbol,
                          type="tertiary")
        if clear:
            st.session_state.setdefault("research_sessions", {}).pop(symbol, None)
        question = st.chat_input("Ask about " + symbol, key="ask_" + symbol, max_chars=360)
        question = question or st.session_state.pop("pending_" + symbol, "")
        if (question or full) and not clear:
            with st.spinner("Checking evidence and calculating…"):
                record = collect(data, name)

                def load(symbol):
                    from equitylens.data.provider import snapshot
                    from equitylens.ui.valuation import annual
                    other = snapshot(symbol)
                    return other, annual(other)

                def research(symbol):
                    from equitylens.data.market import matches
                    from equitylens.data.provider import snapshot
                    other = snapshot(symbol)
                    if other.symbol != symbol or not matches(symbol, other.info):
                        raise ValueError("Unverified issuer")
                    return collect(other, other.info.get("longName") or other.info.get("shortName") or symbol)

                respond(st.session_state, record, question, cfg if online else Config(), full,
                        loader=load, research=research)
        history = conversation(st.session_state, {"symbol": symbol})["history"]
        if history:
            with st.container(height=480 if compact else 640):
                for item in reversed(history):
                    st.text(item["question"])
                    display(item)
                    st.divider()
            st.caption("Newest first · Earlier answers retain their original evidence dates.")
        if compact:
            if st.button("Open full assistant", icon=":material/open_in_full:", width="stretch"):
                st.session_state.section = "AI Research Assistant"
                st.rerun()
