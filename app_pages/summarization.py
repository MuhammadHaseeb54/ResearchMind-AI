"""Page 4 — AI Summarization (Hierarchical PDF Summarization + Preserved Quick Title Mode)."""

from __future__ import annotations

import json

import streamlit as st

from config.settings import LEGACY_SUMMARY_STYLES, PREDEFINED_PAPERS, SUMMARY_STYLES
from prompts.templates import LEGACY_TITLE_SUMMARY_PROMPT
from ui.components import (
    render_api_status_banner,
    render_document_selector,
    render_fallback_notice,
    render_model_selector,
)
from ui.state import get_repository, get_summarizer

repo = get_repository()
summarizer = get_summarizer()
docs = repo.list_documents()

st.caption(
    "Generate structured, hierarchical summaries strictly grounded in your uploaded PDFs — "
    "or use the preserved Quick Title Mode for landmark papers."
)
render_api_status_banner()

tab_pdf, tab_title, tab_history = st.tabs(
    [
        "Uploaded PDF summarization (hierarchical)",
        "Quick title summarizer (preserved legacy mode)",
        "Saved summaries",
    ]
)

# ------------------------------------------------------------------
# Tab 1: Upgraded Document-Grounded Hierarchical Summarization
# ------------------------------------------------------------------
with tab_pdf:
    c1, c2, c3 = st.columns([2, 1, 1])
    with c1:
        selected_doc = render_document_selector(docs, key="sum_doc_select")
    with c2:
        summary_type = st.selectbox("Summary type", options=SUMMARY_STYLES, key="sum_type_select")
    with c3:
        model_name = render_model_selector(key="sum_model_select")

    if selected_doc and st.button(
        "Generate structured summary",
        type="primary",
        icon=":material/auto_awesome:",
    ):
        pbar = st.progress(0.0, text="Preparing document sections...")
        summary_obj, markdown_text = summarizer.summarize_document(
            selected_doc,
            summary_type=summary_type,
            model_name=model_name,
            save_to_db=True,
            progress_callback=lambda pct, msg: pbar.progress(min(max(pct, 0.0), 1.0), text=msg),
        )
        pbar.empty()
        saved_latest = repo.list_summaries(document_id=selected_doc.id, limit=1)
        st.session_state.latest_summary_id = saved_latest[0].id if saved_latest else None
        st.session_state.latest_summary_md = markdown_text
        st.session_state["latest_summary_obj"] = summary_obj.model_dump()

    if st.session_state.get("latest_summary_obj"):
        data = st.session_state["latest_summary_obj"]
        render_fallback_notice(data.get("used_fallback", False), data.get("fallback_note", ""))

        st.subheader(data.get("paper_title", "Summary"), icon=":material/summarize:")
        st.markdown(
            f":blue-badge[{data.get('summary_type', 'Summary')}] "
            f":green-badge[Document-grounded · {len(data.get('supporting_pages', []))} pages]"
        )

        # Structured card overview
        with st.container(border=True):
            st.markdown("**Executive overview**")
            st.write(data.get("executive_overview", ""))

        col_a, col_b = st.columns(2)
        with col_a:
            with st.container(border=True):
                st.markdown("**1. Research problem**")
                st.write(data.get("research_problem", ""))
                st.markdown("**2. Research objectives**")
                st.write(data.get("research_objectives", ""))
                st.markdown("**3. Main contributions**")
                for item in data.get("main_contributions", []) or ["Not explicitly stated."]:
                    st.markdown(f"- {item}")
                st.markdown("**4. Research methodology**")
                st.write(data.get("research_methodology", ""))
                st.markdown("**5. Algorithms and models**")
                st.write(", ".join(data.get("algorithms_and_models", [])) or "Not explicitly stated.")
                st.markdown("**6. Dataset information**")
                st.write(data.get("dataset_information", ""))

        with col_b:
            with st.container(border=True):
                st.markdown("**7. Experimental setup**")
                st.write(data.get("experimental_setup", ""))
                st.markdown("**8. Evaluation metrics**")
                st.write(", ".join(data.get("evaluation_metrics", [])) or "Not explicitly stated.")
                st.markdown("**9. Important results**")
                st.write(data.get("important_results", ""))
                st.markdown("**10. Limitations**")
                for item in data.get("limitations", []) or ["Not explicitly stated."]:
                    st.markdown(f"- {item}")
                st.markdown("**11. Future research directions**")
                for item in data.get("future_research_directions", []) or ["Not explicitly stated."]:
                    st.markdown(f"- {item}")
                st.markdown("**12. Overall significance**")
                st.write(data.get("overall_significance", ""))

        if data.get("section_summaries"):
            with st.expander("Section-wise summaries", icon=":material/menu_book:"):
                for sec in data["section_summaries"]:
                    st.markdown(
                        f"**{sec.get('heading', 'Section')}** :gray-badge[Pages {sec.get('page_range', '')}]"
                    )
                    st.write(sec.get("summary", ""))

        # Editable Markdown + Save + Download
        with st.expander("Edit and save summary markdown", icon=":material/article:"):
            edited_md = st.text_area(
                "Editable summary",
                value=st.session_state.latest_summary_md,
                height=340,
                key="editable_summary_box",
            )
            b1, b2 = st.columns([1, 1])
            with b1:
                if st.button("Save edits to database", icon=":material/save:"):
                    if st.session_state.latest_summary_id:
                        repo.update_summary_markdown(st.session_state.latest_summary_id, edited_md)
                        st.session_state.latest_summary_md = edited_md
                        st.toast("Saved edited summary.")
            with b2:
                st.download_button(
                    "Download Markdown",
                    data=edited_md.encode("utf-8"),
                    file_name="research_summary.md",
                    mime="text/markdown",
                    icon=":material/download:",
                )

# ------------------------------------------------------------------
# Tab 2: Preserved Legacy Title-Based Summarizer
# ------------------------------------------------------------------
with tab_title:
    st.caption(
        "Preserved from the original Research Paper Summarizer: select a landmark paper or enter any custom title. "
        "Note: Title mode uses general LLM knowledge rather than uploaded PDF pages."
    )
    lc1, lc2 = st.columns(2)
    with lc1:
        legacy_model = render_model_selector(key="legacy_model_select", label="Choose AI model")
    with lc2:
        legacy_style = st.selectbox("Summary style", options=LEGACY_SUMMARY_STYLES, key="legacy_style")

    predefined_choice = st.selectbox(
        "Select predefined research paper", options=PREDEFINED_PAPERS, key="legacy_paper_choice"
    )
    if predefined_choice == "Custom Paper (Enter Below)":
        custom_title = st.text_input(
            "Enter custom paper title", placeholder="e.g., Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks"
        )
    else:
        custom_title = predefined_choice

    if st.button("Generate title summary", type="primary", icon=":material/auto_awesome:", key="legacy_run_btn"):
        if not custom_title.strip():
            st.warning("Please enter a paper title.")
        else:
            with st.spinner(f"Generating {legacy_style} summary using {legacy_model}..."):
                md_out, used_fb, fb_reason = summarizer.summarize_by_title(
                    paper_title=custom_title.strip(),
                    style=legacy_style,
                    model_name=legacy_model,
                    save_to_db=True,
                )
            render_fallback_notice(used_fb, fb_reason)
            st.markdown(":orange-badge[General AI knowledge — no PDF uploaded]")
            st.markdown(md_out)

    with st.expander("View prompt template", icon=":material/article:"):
        if custom_title.strip():
            st.code(
                LEGACY_TITLE_SUMMARY_PROMPT.format(paper_title=custom_title.strip(), style=legacy_style),
                language="text",
            )

# ------------------------------------------------------------------
# Tab 3: Saved Summary History
# ------------------------------------------------------------------
with tab_history:
    saved = repo.list_summaries(limit=30)
    if not saved:
        st.caption("No saved summaries yet.")
    else:
        for s in saved:
            badge = ":green-badge[PDF-Grounded]" if s.is_grounded else ":blue-badge[Title Mode]"
            with st.expander(f"{s.paper_title} — {s.summary_type} ({s.model_name})"):
                st.markdown(badge)
                st.markdown(s.rendered_markdown)
                st.download_button(
                    "Download Markdown",
                    data=s.rendered_markdown.encode("utf-8"),
                    file_name=f"summary_{s.id}.md",
                    mime="text/markdown",
                    key=f"dl_sum_{s.id}",
                    icon=":material/download:",
                )
