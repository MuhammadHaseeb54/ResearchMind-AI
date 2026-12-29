"""Page 10 — Reports and Exports (Professional PDF, DOCX, Markdown, and TXT report generation)."""

from __future__ import annotations

import json
from pathlib import Path

import streamlit as st

from modules.report_generator import ReportGenerator
from ui.components import render_document_selector
from ui.state import get_report_generator, get_repository

repo = get_repository()
generator = get_report_generator()
docs = repo.list_documents()

st.caption(
    "Compile your document metadata, structured summaries, extracted datasets/models, gap insights, "
    "and source citations into professionally formatted PDF, DOCX, Markdown, or TXT reports."
)

tab_create, tab_history = st.tabs(["Generate new report", "Exported report history"])

with tab_create:
    if not docs:
        st.info(
            "Upload a research paper first in **Upload research papers** to generate a full analysis report.",
            icon=":material/description:",
        )
    else:
        selected_doc = render_document_selector(docs, key="report_doc_select")
        if selected_doc:
            saved_sums = repo.list_summaries(document_id=selected_doc.id, limit=10)
            saved_exts = repo.list_extracted_info(document_id=selected_doc.id, limit=5)
            saved_gaps = repo.list_gap_analyses(limit=10)
            saved_comps = repo.list_comparisons(limit=10)

            summary_data = None
            model_used = st.session_state.active_model
            if saved_sums:
                sum_map = {f"#{s.id} · {s.summary_type} ({s.model_name})": s for s in saved_sums}
                chosen_sum_lbl = st.selectbox("Include saved summary", options=list(sum_map.keys()))
                chosen_sum = sum_map[chosen_sum_lbl]
                model_used = chosen_sum.model_name
                try:
                    summary_data = json.loads(chosen_sum.structured_json or "{}")
                except json.JSONDecodeError:
                    summary_data = None
            else:
                st.caption(
                    "No saved summary found for this paper yet — the report will include extracted document "
                    "metadata and abstract. Run **AI summarization** first for full 12-dimension coverage."
                )

            extraction_data = None
            if saved_exts:
                try:
                    extraction_data = json.loads(saved_exts[0].result_json or "{}")
                except json.JSONDecodeError:
                    extraction_data = None

            gap_data = None
            if saved_gaps:
                include_gap = st.checkbox("Include latest saved Research Gap Analysis", value=False)
                if include_gap:
                    try:
                        gap_data = json.loads(saved_gaps[0].result_json or "{}")
                    except json.JSONDecodeError:
                        gap_data = None

            comp_data = None
            if saved_comps:
                include_comp = st.checkbox("Include latest saved Paper Comparison insights", value=False)
                if include_comp:
                    try:
                        comp_data = json.loads(saved_comps[0].result_json or "{}")
                    except json.JSONDecodeError:
                        comp_data = None

            fmt = st.segmented_control(
                "Export format",
                options=["PDF", "DOCX", "MD", "TXT"],
                default="PDF",
            )
            chosen_fmt = (fmt or "PDF").lower()

            payload = ReportGenerator.build_payload_from_document(
                selected_doc,
                summary_data=summary_data,
                extraction_data=extraction_data,
                gap_data=gap_data,
                comparison_data=comp_data,
                model_name=model_used,
            )

            with st.expander("Preview report content (Markdown)", icon=":material/article:"):
                st.markdown(ReportGenerator.render_markdown(payload))

            if st.button(
                f"Generate {chosen_fmt.upper()} report",
                type="primary",
                icon=":material/description:",
            ):
                with st.spinner(f"Building {chosen_fmt.upper()} report..."):
                    out_path = generator.export(payload, chosen_fmt, save_record=True)
                st.success(f"Report saved to `{out_path.name}`.", icon=":material/check_circle:")
                mime_map = {
                    "pdf": "application/pdf",
                    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    "md": "text/markdown",
                    "txt": "text/plain",
                }
                st.download_button(
                    f"Download {out_path.name}",
                    data=out_path.read_bytes(),
                    file_name=out_path.name,
                    mime=mime_map[chosen_fmt],
                    icon=":material/download:",
                )

with tab_history:
    reports = repo.list_exported_reports(limit=40)
    if not reports:
        st.caption("No exported reports yet.")
    else:
        mime_map = {
            "pdf": "application/pdf",
            "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "md": "text/markdown",
            "txt": "text/plain",
        }
        for r in reports:
            p = Path(r.file_path)
            with st.container(border=True):
                c1, c2 = st.columns([3, 1])
                with c1:
                    st.markdown(f"**{r.title}** :blue-badge[{r.report_format.upper()}]")
                    st.caption(f"File: `{p.name}`")
                with c2:
                    if p.exists():
                        st.download_button(
                            "Download",
                            data=p.read_bytes(),
                            file_name=p.name,
                            mime=mime_map.get(r.report_format, "application/octet-stream"),
                            key=f"hist_rep_{r.id}",
                            icon=":material/download:",
                            width="stretch",
                        )
                    else:
                        st.caption("File moved/removed")
