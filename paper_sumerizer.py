"""Preserved and upgraded standalone Quick Paper Summarizer entrypoint.

For the full ResearchMind AI platform (PDF upload, OCR, FAISS RAG Chat, Comparison,
Gap Analysis, Structured Extraction, Assistant, and PDF/DOCX Reports), run:
    streamlit run app.py
"""

from __future__ import annotations

import streamlit as st

from config.settings import LEGACY_SUMMARY_STYLES, MODEL_REGISTRY, PREDEFINED_PAPERS
from database.repository import ResearchRepository
from modules.summarizer import PaperSummarizer
from prompts.templates import LEGACY_TITLE_SUMMARY_PROMPT
from services.llm_service import LLMService

st.set_page_config(
    page_title="Research Paper Summarizer — ResearchMind AI",
    page_icon=":material/summarize:",
    layout="wide",
)

st.title("Research paper summarizer (quick title mode)", icon=":material/summarize:")
st.info(
    "This preserves the original title-based summarizer with updated LangChain & HuggingFace APIs. "
    "Launch the full multi-page **ResearchMind AI** platform with PDF upload, RAG chat, comparison, "
    "gap analysis, and report exports via `streamlit run app.py`.",
    icon=":material/auto_awesome:",
)


@st.cache_resource
def _get_services():
    repo = ResearchRepository()
    llm = LLMService()
    return PaperSummarizer(repository=repo, llm_service=llm), llm


summarizer, llm_service = _get_services()

if not llm_service.has_api_token:
    st.warning(
        "`HUGGINGFACEHUB_API_TOKEN` not found in `.env`. Add your token to `.env` or enter one below for this session.",
        icon=":material/warning:",
    )
    entered = st.text_input(
        "HuggingFace API token (session only)",
        type="password",
        placeholder="hf_...",
    )
    if entered.strip():
        llm_service.set_api_token(entered.strip())

# Preserve all 3 original models first, plus new options
original_models = [k for k, v in MODEL_REGISTRY.items() if v.is_legacy_original]
other_models = [k for k, v in MODEL_REGISTRY.items() if not v.is_legacy_original]
selected_model = st.selectbox("Choose model", options=original_models + other_models)

selected_paper = st.selectbox("Select research paper", options=PREDEFINED_PAPERS)
if selected_paper == "Custom Paper (Enter Below)":
    paper_title = st.text_input(
        "Enter custom paper title", placeholder="Type your paper title here..."
    )
else:
    paper_title = selected_paper

style = st.selectbox("Summary style", options=LEGACY_SUMMARY_STYLES)

if st.button("Generate summary", type="primary", icon=":material/auto_awesome:"):
    if not paper_title.strip():
        st.warning("Please enter a paper title.")
    else:
        with st.spinner(f"Generating {style} summary with {selected_model}..."):
            summary_md, used_fallback, fallback_reason = summarizer.summarize_by_title(
                paper_title=paper_title.strip(),
                style=style,
                model_name=selected_model,
                save_to_db=True,
            )
        if used_fallback:
            st.warning(f"Fallback response used: {fallback_reason}", icon=":material/warning:")
        else:
            st.success("Summary generated and saved to history.", icon=":material/check_circle:")
        st.markdown(summary_md)

with st.expander("View prompt template", icon=":material/article:"):
    if paper_title.strip():
        st.code(
            LEGACY_TITLE_SUMMARY_PROMPT.format(paper_title=paper_title.strip(), style=style),
            language="text",
        )
