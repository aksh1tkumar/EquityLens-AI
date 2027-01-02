"""On-demand generation. Only the current session owns the buffers."""

import streamlit as st

from equitylens.ai.assistant import conversation
from equitylens.data.market import matches
from equitylens.reports.common import prepare, filename
from equitylens.ui.evidence import collect


def render(data, name):
    st.subheader("Research Reports")
    if data is None or not matches(data.symbol, data.info):
        st.info("Verified company data is required. Use a connected private session and refresh the listing.")
        return
    evidence = collect(data, name, with_index=True, discover=False)
    r = prepare(evidence)
    from equitylens.reports.valuation_export_v6 import panel
    panel(r)
