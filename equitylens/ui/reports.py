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
    st.caption("Both downloads use the same annual base. Visit Peer Comparison and Valuation first to "
               "include current selections. Otherwise generation checks up to 12 candidates for six comparable peers. Reports are private.")
    pending = st.session_state.pop("discover_report_peers", None) == data.symbol
    with st.spinner("Checking current sources and comparable listings…"):
        evidence = collect(data, name, with_index=True, discover=pending)
    brief = conversation(st.session_state, evidence)["summary"]
    r = prepare(evidence, brief)
    st.text("\n".join(r["references"][:3]))
    st.caption(f"Matched peers · {len(r['peers'])}  |  Ownership periods · {len(r['holdings'])}  |  "
               f"Research · {r['brief']['mode'] if r['brief'] else 'Local analytical mode'}")
    if not r["model"]:
        st.info(r["restriction"])
    if r["ownership"].get("source","").startswith("Manual"):
        st.warning("Includes unverified ownership from this session. Keep the files private.")
    if r["notices"]:
        with st.expander("Source limitations"):
            st.text("\n".join(r["notices"]))
    key = ("five-v1", data.symbol, evidence["id"], evidence["benchmark"].to_json(), tuple(evidence["notices"]), r["brief"]["time"] if r["brief"] else None)
    saved = st.session_state.get("report_buffers")
    if saved and saved[0] != key:
        st.session_state.pop("report_buffers")
        saved = None
    if st.button("Generate both reports", type="primary", icon=":material/description:",
                 on_click=st.session_state.__setitem__, args=("discover_report_peers", data.symbol)):
        from equitylens.reports.pdf import pdf
        from equitylens.reports.workbook import workbook
        with st.spinner("Preparing PDF pages and Excel formulas…"):
            files = {}
            for ext, renderer in [("pdf",pdf), ("xlsx",workbook)]:
                try:
                    files[ext] = (filename(r,ext), renderer(r))
                except Exception:
                    st.error(f"{ext.upper()} generation unavailable. Check Methodology → Research reports.")
            saved = (key, r["generated"], files)
            st.session_state.report_buffers = saved
    if saved and saved[2]:
        st.success(f"Ready · {saved[1]:%d %b %Y %H:%M IST} · {data.symbol}")
        for ext,(file,content) in saved[2].items():
            label, mime = (("Download PDF Research Report", "application/pdf") if ext=="pdf" else
                           ("Download Excel Dashboard",
                            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"))
            st.download_button(label, content, file, mime=mime, on_click="ignore", icon=":material/download:")
        st.caption("Excel recalculates on opening. A static viewer may show blank formula cells.")
