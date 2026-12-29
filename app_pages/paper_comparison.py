"""Page 6 — Research Paper Comparison (Side-by-side table separating extracted facts from AI synthesis)."""

from __future__ import annotations

import json

import pandas as pd
import streamlit as st

from ui.components import (
    render_api_status_banner,
    render_fallback_notice,
    render_model_selector,
    render_multi_document_selector,
)
from ui.state import get_comparator, get_repository

repo = get_repository()
comparator = get_comparator()
docs = repo.list_documents()

st.caption(
    "Compare two or more uploaded research papers side-by-side across methodology, datasets, models, "
    "metrics, results, contributions, and limitations."
)
render_api_status_banner()

tab_run, tab_saved = st.tabs(["Compare papers", "Saved comparisons"])

with tab_run:
    if len(docs) < 2:
        st.info(
            "Upload at least **two** research papers in **Upload research papers** to run a multi-paper comparison.",
            icon=":material/compare:",
        )
    else:
        c1, c2 = st.columns([3, 1])
        with c1:
            chosen_docs = render_multi_document_selector(
                docs,
                label="Select 2 or more papers to compare",
                key="compare_docs_select",
                default_count=2,
            )
        with c2:
            model_name = render_model_selector(key="compare_model_select")

        if st.button(
            "Run multi-paper comparison",
            type="primary",
            icon=":material/compare:",
            disabled=len(chosen_docs) < 2,
        ):
            pbar = st.progress(0.0, text="Extracting profiles...")
            result = comparator.compare(
                chosen_docs,
                model_name=model_name,
                save_to_db=True,
                progress_callback=lambda pct, msg: pbar.progress(min(max(pct, 0.0), 1.0), text=msg),
            )
            pbar.empty()
            st.session_state.latest_comparison = result.model_dump()

        if st.session_state.latest_comparison:
            comp = st.session_state.latest_comparison
            render_fallback_notice(comp.get("used_fallback", False), comp.get("fallback_note", ""))

            # Section 1: Extracted Paper Facts
            st.subheader("Extracted paper comparison matrix", icon=":material/table_chart:")
            st.markdown(
                ":green-badge[Extracted directly from uploaded papers] "
                "Each column reflects information extracted from the corresponding PDF."
            )

            rows = []
            for row in comp.get("comparison_table", []):
                entry = {"Dimension": row["dimension"]}
                entry.update(row.get("values_by_paper", {}))
                rows.append(entry)
            comp_df = pd.DataFrame(rows)
            st.dataframe(
                comp_df,
                width="stretch",
                hide_index=True,
                alt="Side-by-side comparison table across 12 research paper dimensions",
            )

            dl1, dl2 = st.columns(2)
            with dl1:
                st.download_button(
                    "Download comparison CSV",
                    data=comp_df.to_csv(index=False).encode("utf-8"),
                    file_name="paper_comparison.csv",
                    mime="text/csv",
                    icon=":material/download:",
                )
            with dl2:
                st.download_button(
                    "Download full comparison JSON",
                    data=json.dumps(comp, indent=2, ensure_ascii=False).encode("utf-8"),
                    file_name="paper_comparison.json",
                    mime="application/json",
                    icon=":material/download:",
                )

            # Section 2: Clearly Labeled AI Interpretations
            st.subheader("Comparative synthesis and insights", icon=":material/auto_awesome:")
            st.markdown(
                ":violet-badge[AI-generated interpretation] "
                "Synthesized from the extracted paper profiles above."
            )

            col_s, col_d = st.columns(2)
            with col_s:
                with st.container(border=True):
                    st.markdown("**Similarities**")
                    for item in comp.get("similarities", []):
                        st.markdown(f"- {item}")
            with col_d:
                with st.container(border=True):
                    st.markdown("**Key differences**")
                    for item in comp.get("differences", []):
                        st.markdown(f"- {item}")

            with st.container(border=True):
                st.markdown("**Methodological comparison**")
                st.write(comp.get("methodological_comparison", ""))

            sw = comp.get("strengths_and_weaknesses", {})
            if sw:
                st.markdown("**Strengths and weaknesses by paper**")
                sw_cols = st.columns(min(len(sw), 3))
                for idx, (paper_title, details) in enumerate(sw.items()):
                    with sw_cols[idx % len(sw_cols)]:
                        with st.container(border=True):
                            st.markdown(f"**{paper_title[:65]}**")
                            st.markdown(":green-badge[Strengths]")
                            for s_item in details.get("strengths", []):
                                st.markdown(f"- {s_item}")
                            st.markdown(":orange-badge[Weaknesses]")
                            for w_item in details.get("weaknesses", []):
                                st.markdown(f"- {w_item}")

            with st.container(border=True):
                st.markdown("**Research insights**")
                for ins in comp.get("research_insights", []):
                    st.markdown(f"- {ins}")

with tab_saved:
    saved_comps = repo.list_comparisons(limit=25)
    if not saved_comps:
        st.caption("No saved paper comparisons yet.")
    else:
        for sc in saved_comps:
            with st.expander(f"{sc.title} ({sc.model_name})"):
                try:
                    data = json.loads(sc.result_json)
                    rows = []
                    for r in data.get("comparison_table", []):
                        entry = {"Dimension": r["dimension"]}
                        entry.update(r.get("values_by_paper", {}))
                        rows.append(entry)
                    if rows:
                        st.dataframe(
                            pd.DataFrame(rows),
                            width="stretch",
                            hide_index=True,
                            alt=f"Saved comparison table for {sc.title}",
                        )
                    st.markdown("**Methodological comparison:** " + data.get("methodological_comparison", ""))
                except Exception as exc:
                    st.error(f"Could not parse saved comparison: {exc}")
