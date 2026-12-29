"""Page 1 — ResearchMind AI Dashboard (100% live database metrics, zero fake stats)."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from ui.components import render_api_status_banner
from ui.state import get_repository, get_vector_store

repo = get_repository()
stats = repo.get_dashboard_stats()
docs = repo.list_documents()
recent_summaries = repo.list_summaries(limit=6)
vec_stats = get_vector_store(st.session_state.embedding_model).stats()

st.caption(
    "Real-time overview of your uploaded research library, FAISS vector index, and AI analysis activity."
)
render_api_status_banner()

# ------------------------------------------------------------------
# KPI Cards
# ------------------------------------------------------------------
k1, k2, k3, k4 = st.columns(4)
with k1:
    with st.container(border=True):
        st.metric("Uploaded papers", stats["total_documents"], help="Total deduplicated PDFs in SQLite")
        st.caption(f"{stats['indexed_documents']} indexed in FAISS")
with k2:
    with st.container(border=True):
        st.metric("Total analyses", stats["total_analyses"], help="Summaries, comparisons, gaps, extractions, and chat sessions")
        st.caption(f"{stats['total_summaries']} summaries · {stats['total_comparisons']} comparisons")
with k3:
    with st.container(border=True):
        st.metric("Indexed pages", stats["total_pages"], help="Total pages extracted across library")
        st.caption(f"{stats['total_ocr_pages']} OCR pages · {vec_stats['total_chunks']} vector chunks")
with k4:
    with st.container(border=True):
        st.metric("Exported reports", stats["total_exports"], help="Saved PDF, DOCX, Markdown, and TXT reports")
        st.caption(f"{stats['total_chat_messages']} chat turns · {stats['total_gap_analyses']} gap reports")

# ------------------------------------------------------------------
# Quick Actions
# ------------------------------------------------------------------
st.subheader("Quick actions", icon=":material/bolt:")
qa1, qa2, qa3, qa4 = st.columns(4)
with qa1:
    if st.button("Upload papers", icon=":material/upload_file:", type="primary", width="stretch"):
        st.switch_page("app_pages/upload_papers.py")
with qa2:
    if st.button("Summarize paper", icon=":material/summarize:", width="stretch"):
        st.switch_page("app_pages/summarization.py")
with qa3:
    if st.button("Chat with PDF", icon=":material/chat:", width="stretch"):
        st.switch_page("app_pages/chat_with_paper.py")
with qa4:
    if st.button("Compare papers", icon=":material/compare:", width="stretch"):
        st.switch_page("app_pages/paper_comparison.py")

# ------------------------------------------------------------------
# Analytics Charts
# ------------------------------------------------------------------
left_col, right_col = st.columns(2)

with left_col:
    with st.container(border=True):
        st.subheader("Research activity overview", icon=":material/analytics:")
        activity_df = pd.DataFrame(
            [
                {"Category": "Summaries", "Count": stats["total_summaries"]},
                {"Category": "Chat sessions", "Count": stats["total_chat_sessions"]},
                {"Category": "Comparisons", "Count": stats["total_comparisons"]},
                {"Category": "Gap analyses", "Count": stats["total_gap_analyses"]},
                {"Category": "Extractions", "Count": stats["total_extractions"]},
                {"Category": "Reports", "Count": stats["total_exports"]},
            ]
        )
        if activity_df["Count"].sum() > 0:
            fig = px.bar(
                activity_df,
                x="Category",
                y="Count",
                color="Category",
                text="Count",
            )
            fig.update_layout(
                showlegend=False,
                margin=dict(l=10, r=10, t=10, b=10),
                height=290,
                xaxis_title="",
                yaxis_title="Completed",
            )
            st.plotly_chart(
                fig,
                width="stretch",
                alt="Bar chart showing counts of completed research analyses by module",
            )
        else:
            st.caption(
                "No analyses recorded yet. Upload a PDF or run a quick summary to populate live activity charts."
            )

with right_col:
    with st.container(border=True):
        st.subheader("Document processing statistics", icon=":material/bar_chart:")
        if docs:
            doc_df = pd.DataFrame(
                [
                    {
                        "Paper": (d.title[:28] + "...") if len(d.title) > 28 else d.title,
                        "Pages": d.page_count,
                        "Chunks": d.chunk_count,
                        "OCR Pages": d.ocr_pages_count,
                    }
                    for d in docs[:10]
                ]
            )
            fig2 = px.bar(
                doc_df,
                x="Paper",
                y=["Pages", "Chunks"],
                barmode="group",
            )
            fig2.update_layout(
                margin=dict(l=10, r=10, t=10, b=10),
                height=290,
                xaxis_title="",
                yaxis_title="Count",
                legend_title="",
            )
            st.plotly_chart(
                fig2,
                width="stretch",
                alt="Grouped bar chart comparing page counts and indexed FAISS chunks per uploaded paper",
            )
        else:
            st.caption("Upload research papers to view page counts, chunk indexing, and OCR statistics.")

# ------------------------------------------------------------------
# Recent Documents & Recent Summaries
# ------------------------------------------------------------------
col_docs, col_sums = st.columns(2)

with col_docs:
    with st.container(border=True):
        st.subheader("Recent documents", icon=":material/library_books:")
        if docs:
            recent_df = pd.DataFrame(
                [
                    {
                        "Title": d.title[:55],
                        "Year": d.publication_year or "—",
                        "Pages": d.page_count,
                        "Chunks": d.chunk_count,
                        "Status": "Indexed" if d.is_indexed else "Processed",
                    }
                    for d in docs[:6]
                ]
            )
            st.dataframe(
                recent_df,
                width="stretch",
                hide_index=True,
                alt="Table of recently uploaded research papers with page and indexing status",
            )
        else:
            st.caption("No documents uploaded yet.")

with col_sums:
    with st.container(border=True):
        st.subheader("Recent summaries", icon=":material/summarize:")
        if recent_summaries:
            for s in recent_summaries:
                badge = ":green-badge[PDF-Grounded]" if s.is_grounded else ":blue-badge[Title Mode]"
                st.markdown(f"**{s.paper_title[:60]}** {badge}")
                st.caption(f"{s.summary_type} · Model: `{s.model_name}`")
        else:
            st.caption("No summaries generated yet.")

# ------------------------------------------------------------------
# Activity Timeline
# ------------------------------------------------------------------
if stats["recent_activities"]:
    with st.expander("Recent platform activity log", icon=":material/article:"):
        act_df = pd.DataFrame(stats["recent_activities"])
        st.dataframe(
            act_df,
            width="stretch",
            hide_index=True,
            alt="Chronological log of recent document uploads and AI analysis events",
        )
