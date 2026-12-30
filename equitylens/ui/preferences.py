"""Local reference viewer and per-session display and sharing choices."""

import os
from pathlib import Path

import streamlit as st

from equitylens.ai.assistant import config

ROOT = Path(__file__).resolve().parents[2]
GUIDES = (
    "Financial statements", "Technical analysis and ownership", "Valuation",
    "Health and risk", "Data sources", "Research assistant", "Research reports",
)


def presentation_locked():
    """A clean checkout has no provider access unless explicitly enabled locally."""
    setting = os.environ.get("EQUITYLENS_DEMO_ONLY")
    if setting is not None:
        return setting != "0"
    # Preserve the private installation's loopback-only launch.
    return not (st.get_option("server.address") == "127.0.0.1"
                and (ROOT / ".streamlit" / "secrets.toml").is_file())


def methodology():
    st.subheader("Methodology")
    choice = st.selectbox("Research guide", GUIDES)
    path = ROOT / "FINANCIAL_METHODOLOGY.md"
    if path.is_file():
        _, found, body = path.read_text(encoding="utf8").partition("# " + choice + "\n")
        if found:
            st.markdown(body.split("\n# ", 1)[0])
            return
    st.info("This guide is unavailable.")


def settings():
    st.subheader("Settings")
    st.caption("Preferences apply to this browser session. Demo mode disconnects providers.")
    st.markdown("#### Overview")
    st.session_state.show_mix = st.toggle("Show ownership chart option", value=st.session_state.get("show_mix", True))
    st.markdown("#### EquityLens Intelligence")
    if presentation_locked():
        st.caption("External AI is disabled for this presentation.")
        return
    cfg = config()
    if cfg.key:
        st.caption(f"{cfg.model} · Up to {cfg.minute} requests per minute and {cfg.daily} daily per session.")
        st.session_state.setdefault("_groq_consent", st.session_state.get("ai_allowed", False))
        st.session_state.ai_allowed = st.toggle(
            "I confirm a free Groq account and consent to sending my question and selected public financial "
            "metrics, including any relevant model assumptions, to Groq.",
            key="_groq_consent")
        st.caption("Groq sharing enabled for this session." if st.session_state.ai_allowed
                   else "Sharing off. Questions stay local.")
    else:
        st.session_state.pop("_groq_consent", None)
        st.session_state.ai_allowed = False
        st.info("Local analytical mode active. " + cfg.reason)
    st.caption("Never enter secrets or private material in questions. Uploaded holdings stay local. "
               "Questions with manual ownership active use local analysis.")
    if st.button("Clear all company conversations"):
        st.session_state.pop("research_sessions", None)
        st.success("Conversation histories and cached responses cleared.")
