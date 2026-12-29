"""Page 8 — Structured Information Extraction (16 academic fields in tables + export)."""

from __future__ import annotations

import json

import pandas as pd
import streamlit as st

from ui.components import (
    render_api_status_banner,
    render_document_selector,
    render_fallback_notice,
    render_model_selector,
)
from ui.state import get_extractor, get_repository

repo = get_repository()
extractor = get_extractor()
docs = repo.list_documents()

st.caption(
    "Extract bibliographic metadata, datasets, dataset sizes, algorithms, model architectures, "
    "evaluation metrics, experimental results, limitations, future work, and references without fabricating missing values."
)
render_api_status_banner()

tab_extract, tab_saved = st.tabs(["Extract structured info", "Saved extractions"])

with tab_extract:
    c1, c2 = st.columns([2, 1])
    with c1:
        selected_doc = render_document_selector(docs, key="extract_doc_select")
    with c2:
        model_name = render_model_selector(key="extract_model_select")

    if selected_doc and st.button(
        "Extract structured information",
        type="primary",
        icon=":material/table_chart:",
    ):
        with st.spinner(f"Extracting structured fields from '{selected_doc.title[:50]}'..."):
            extracted = extractor.extract(selected_doc, model_name=model_name, save_to_db=True)
        st.session_state.latest_extraction = extracted.model_dump()

    if st.session_state.latest_extraction:
        ext = st.session_state.latest_extraction
        render_fallback_notice(ext.get("used_fallback", False), ext.get("fallback_note", ""))

        # Bibliographic Table
        st.subheader("Bibliographic metadata", icon=":material/article:")
        bib_df = pd.DataFrame(
            [
                {"Field": "Paper title", "Extracted value": ext.get("paper_title", "Not specified in document")},
                {"Field": "Authors", "Extracted value": ", ".join(ext.get("authors", [])) or "Not specified in document"},
                {"Field": "Publication year", "Extracted value": ext.get("publication_year", "Not specified in document")},
                {"Field": "Keywords", "Extracted value": ", ".join(ext.get("keywords", [])) or "Not specified in document"},
            ]
        )
        st.dataframe(
            bib_df,
            width="stretch",
            hide_index=True,
            alt="Extracted bibliographic metadata table for the selected paper",
        )

        with st.container(border=True):
            st.markdown("**Abstract**")
            st.write(ext.get("abstract", "Not specified in document"))

        # Technical Components Table
        st.subheader("Technical components & datasets", icon=":material/science:")
        tech_df = pd.DataFrame(
            [
                {"Component": "Datasets", "Extracted details": ", ".join(ext.get("dataset_names", [])) or "Not specified in document"},
                {
                    "Component": "Dataset sizes",
                    "Extracted details": "; ".join(f"{k}: {v}" for k, v in ext.get("dataset_sizes", {}).items())
                    or "Not specified in document",
                },
                {"Component": "Algorithms", "Extracted details": ", ".join(ext.get("algorithms", [])) or "Not specified in document"},
                {"Component": "Model architectures", "Extracted details": ", ".join(ext.get("model_architectures", [])) or "Not specified in document"},
                {"Component": "Evaluation metrics", "Extracted details": ", ".join(ext.get("evaluation_metrics", [])) or "Not specified in document"},
            ]
        )
        st.dataframe(
            tech_df,
            width="stretch",
            hide_index=True,
            alt="Table of extracted datasets, sizes, algorithms, architectures, and evaluation metrics",
        )

        col_m, col_r = st.columns(2)
        with col_m:
            with st.container(border=True):
                st.markdown("**Research objectives**")
                for obj in ext.get("research_objectives", []) or ["Not specified in document"]:
                    st.markdown(f"- {obj}")
                st.markdown("**Methodology**")
                st.write(ext.get("methodology", "Not specified in document"))

        with col_r:
            with st.container(border=True):
                st.markdown("**Experimental results**")
                for res in ext.get("experimental_results", []) or ["Not specified in document"]:
                    st.markdown(f"- {res}")
                st.markdown("**Limitations**")
                for lim in ext.get("limitations", []) or ["Not specified in document"]:
                    st.markdown(f"- {lim}")
                st.markdown("**Future work**")
                for fw in ext.get("future_work", []) or ["Not specified in document"]:
                    st.markdown(f"- {fw}")

        refs = ext.get("references", [])
        if refs:
            with st.expander(f"Extracted references ({len(refs)})", icon=":material/menu_book:"):
                for idx, ref in enumerate(refs, start=1):
                    st.markdown(f"{idx}. {ref}")

        # Export buttons
        e1, e2 = st.columns(2)
        with e1:
            st.download_button(
                "Export extracted JSON",
                data=json.dumps(ext, indent=2, ensure_ascii=False).encode("utf-8"),
                file_name="extracted_paper_info.json",
                mime="application/json",
                icon=":material/download:",
            )
        with e2:
            combined_csv = pd.concat(
                [
                    bib_df.rename(columns={"Field": "Category", "Extracted value": "Value"}),
                    tech_df.rename(columns={"Component": "Category", "Extracted details": "Value"}),
                ],
                ignore_index=True,
            ).to_csv(index=False)
            st.download_button(
                "Export summary CSV",
                data=combined_csv.encode("utf-8"),
                file_name="extracted_paper_info.csv",
                mime="text/csv",
                icon=":material/download:",
            )

with tab_saved:
    saved = repo.list_extracted_info(limit=25)
    if not saved:
        st.caption("No saved extractions yet.")
    else:
        for item in saved:
            try:
                data = json.loads(item.result_json)
                title = data.get("paper_title", f"Document #{item.document_id}")
            except Exception:
                data = {}
                title = f"Document #{item.document_id}"
            with st.expander(f"{title} ({item.model_name})"):
                st.json(data)
