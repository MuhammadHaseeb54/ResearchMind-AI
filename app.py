"""ResearchMind AI — Main Streamlit Multi-Page Entrypoint."""

from __future__ import annotations

import streamlit as st

from ui.components import render_sidebar_status
from ui.state import init_session_state

st.set_page_config(
    page_title="ResearchMind AI — Research Paper Intelligence",
    page_icon=":material/science:",
    layout="wide",
    initial_sidebar_state="expanded",
)

init_session_state()

pages = {
    "Workspace": [
        st.Page(
            "app_pages/dashboard.py",
            title="Dashboard",
            icon=":material/dashboard:",
            default=True,
        ),
        st.Page(
            "app_pages/upload_papers.py",
            title="Upload research papers",
            icon=":material/upload_file:",
        ),
        st.Page(
            "app_pages/paper_library.py",
            title="Paper library",
            icon=":material/library_books:",
        ),
    ],
    "Intelligence": [
        st.Page(
            "app_pages/summarization.py",
            title="AI summarization",
            icon=":material/summarize:",
        ),
        st.Page(
            "app_pages/chat_with_paper.py",
            title="Chat with research paper",
            icon=":material/chat:",
        ),
        st.Page(
            "app_pages/info_extraction.py",
            title="Information extraction",
            icon=":material/table_chart:",
        ),
    ],
    "Synthesis & Export": [
        st.Page(
            "app_pages/paper_comparison.py",
            title="Research paper comparison",
            icon=":material/compare:",
        ),
        st.Page(
            "app_pages/research_gap.py",
            title="Research gap analysis",
            icon=":material/troubleshoot:",
        ),
        st.Page(
            "app_pages/research_assistant.py",
            title="AI research assistant",
            icon=":material/psychology:",
        ),
        st.Page(
            "app_pages/reports_exports.py",
            title="Reports and exports",
            icon=":material/description:",
        ),
    ],
    "System": [
        st.Page(
            "app_pages/settings.py",
            title="Settings",
            icon=":material/settings:",
        ),
    ],
}

current_page = st.navigation(pages, position="sidebar")

with st.sidebar:
    st.markdown("### :material/science: ResearchMind AI")
    st.caption("AI-Powered Research Paper Analysis & Intelligence Platform")

render_sidebar_status()

st.title(current_page.title, icon=current_page.icon)
current_page.run()
