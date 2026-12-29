"""Page 7 — Research Gap Analysis (Strictly distinguishes documented limitations, collection patterns, and AI ideas)."""

from __future__ import annotations

import json

import streamlit as st

from ui.components import (
    render_api_status_banner,
    render_fallback_notice,
    render_model_selector,
    render_multi_document_selector,
)
from ui.state import get_gap_analyzer, get_repository

repo = get_repository()
analyzer = get_gap_analyzer()
docs = repo.list_documents()

st.caption(
    "Identify documented limitations, recurring challenges across your paper collection, "
    "and AI-suggested research directions — with strict separation between paper evidence and AI ideas."
)
render_api_status_banner()

tab_run, tab_saved = st.tabs(["Run gap analysis", "Saved gap reports"])

with tab_run:
    if not docs:
        st.info(
            "Upload one or more research papers in **Upload research papers** to analyze research gaps.",
            icon=":material/troubleshoot:",
        )
    else:
        c1, c2 = st.columns([3, 1])
        with c1:
            selected_docs = render_multi_document_selector(
                docs,
                label="Select paper(s) to analyze for gaps",
                key="gap_docs_select",
                default_count=min(3, len(docs)),
            )
        with c2:
            model_name = render_model_selector(key="gap_model_select")

        if st.button(
            "Generate research gap report",
            type="primary",
            icon=":material/troubleshoot:",
            disabled=not selected_docs,
        ):
            pbar = st.progress(0.0, text="Scanning papers for documented limitations...")
            report = analyzer.analyze(
                selected_docs,
                model_name=model_name,
                save_to_db=True,
                progress_callback=lambda pct, msg: pbar.progress(min(max(pct, 0.0), 1.0), text=msg),
            )
            pbar.empty()
            st.session_state.latest_gap_report = report.model_dump()

        if st.session_state.latest_gap_report:
            rep = st.session_state.latest_gap_report
            render_fallback_notice(rep.get("used_fallback", False), rep.get("fallback_note", ""))

            st.info(rep.get("scope_disclaimer", ""), icon=":material/info:")

            # Category 1: Explicitly Documented
            st.subheader("1. Explicitly documented in uploaded papers", icon=":material/menu_book:")
            st.markdown(":green-badge[Direct paper evidence with page references]")

            col_l, col_f = st.columns(2)
            with col_l:
                with st.container(border=True):
                    st.markdown("**Documented limitations**")
                    lims = rep.get("explicit_limitations", [])
                    if lims:
                        for item in lims:
                            pg = ", ".join(map(str, item.get("page_numbers", [])))
                            st.markdown(
                                f"- :blue-badge[{item['paper_title'][:32]} · p. {pg}] {item['statement']}"
                            )
                    else:
                        st.caption("No explicit limitation statements were detected in the selected documents.")

            with col_f:
                with st.container(border=True):
                    st.markdown("**Documented future-work recommendations**")
                    futs = rep.get("explicit_future_work", [])
                    if futs:
                        for item in futs:
                            pg = ", ".join(map(str, item.get("page_numbers", [])))
                            st.markdown(
                                f"- :blue-badge[{item['paper_title'][:32]} · p. {pg}] {item['statement']}"
                            )
                    else:
                        st.caption("No explicit future-work statements were detected in the selected documents.")

            # Category 2: Cross-paper patterns
            st.subheader("2. Patterns identified across supplied collection", icon=":material/analytics:")
            st.markdown(":blue-badge[Collection-level synthesis]")
            with st.container(border=True):
                st.markdown("**Recurring limitations**")
                for item in rep.get("recurring_limitations", []):
                    st.markdown(f"- {item}")
                st.markdown("**Methodological divergences**")
                for item in rep.get("methodological_divergences", []):
                    st.markdown(f"- {item}")
                st.markdown("**Potentially underexplored areas (within uploaded collection)**")
                for item in rep.get("underexplored_areas_in_collection", []):
                    st.markdown(f"- {item}")

            # Category 3: AI-generated opportunities
            st.subheader("3. AI-generated potential research opportunities", icon=":material/auto_awesome:")
            st.markdown(":violet-badge[AI-suggested hypotheses — verify against broader literature]")
            col_d, col_q = st.columns(2)
            with col_d:
                with st.container(border=True):
                    st.markdown("**Suggested research directions**")
                    for d_item in rep.get("suggested_research_directions", []):
                        st.markdown(f"- {d_item}")
            with col_q:
                with st.container(border=True):
                    st.markdown("**Potential research questions**")
                    for q_item in rep.get("potential_research_questions", []):
                        st.markdown(f"- {q_item}")

            st.download_button(
                "Download gap report JSON",
                data=json.dumps(rep, indent=2, ensure_ascii=False).encode("utf-8"),
                file_name="research_gap_report.json",
                mime="application/json",
                icon=":material/download:",
            )

with tab_saved:
    saved_gaps = repo.list_gap_analyses(limit=25)
    if not saved_gaps:
        st.caption("No saved gap analyses yet.")
    else:
        for sg in saved_gaps:
            with st.expander(f"{sg.title} ({sg.model_name})"):
                try:
                    data = json.loads(sg.result_json)
                    st.caption(data.get("scope_disclaimer", ""))
                    st.markdown("**Recurring limitations:**")
                    for r in data.get("recurring_limitations", []):
                        st.markdown(f"- {r}")
                    st.markdown("**Potential research questions:**")
                    for q in data.get("potential_research_questions", []):
                        st.markdown(f"- {q}")
                except Exception as exc:
                    st.error(f"Could not parse saved gap analysis: {exc}")
