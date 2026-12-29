"""Page 9 — AI Research Assistant (10 interactive modes with RAG grounding & transparent labeling)."""

from __future__ import annotations

import streamlit as st

from modules.research_assistant import ASSISTANT_MODES
from services.schema_models import Citation
from ui.components import (
    render_api_status_banner,
    render_citations,
    render_fallback_notice,
    render_model_selector,
    render_multi_document_selector,
)
from ui.state import get_repository, get_research_assistant

repo = get_repository()
assistant = get_research_assistant()
docs = repo.list_documents()
indexed_docs = [d for d in docs if d.is_indexed]

st.caption(
    "Interactive academic assistant for explaining concepts, methodologies, equations, simplifying paragraphs, "
    "generating viva questions, MCQs, slide outlines, and literature review drafts."
)
render_api_status_banner()

c1, c2 = st.columns([2, 1])
with c1:
    mode = st.selectbox(
        "Assistant capability",
        options=list(ASSISTANT_MODES.keys()),
        key="assistant_mode",
    )
with c2:
    model_name = render_model_selector(key="assistant_model")

use_papers = st.toggle(
    "Ground response in uploaded research papers (RAG)",
    value=bool(indexed_docs),
    disabled=not indexed_docs,
    help="When enabled, retrieves relevant passages from selected papers and separates paper facts from general AI knowledge.",
)

selected_doc_ids = []
if use_papers and indexed_docs:
    chosen_docs = render_multi_document_selector(
        indexed_docs,
        label="Reference paper(s) for RAG grounding",
        key="assistant_docs_select",
        default_count=1,
    )
    selected_doc_ids = [d.id for d in chosen_docs]

PLACEHOLDERS = {
    "Explain Technical Concept": "e.g., Explain multi-head scaled dot-product attention and why scaling by sqrt(d_k) matters.",
    "Explain Research Methodology": "e.g., Walk through the end-to-end training and evaluation methodology of the selected paper.",
    "Simplify Complex Paragraph": "Paste a dense academic paragraph here to rewrite in clear plain language...",
    "Generate Viva Questions": "e.g., Generate thesis defense questions focused on methodology validity and ablations.",
    "Generate MCQs with Answers": "e.g., Create 6 graduate-level MCQs covering the paper's architecture and experimental findings.",
    "Generate Presentation Outline": "e.g., Create a 10-minute conference talk slide outline for the selected paper.",
    "Generate Literature Review Draft": "e.g., Draft a literature review comparing approaches across the selected papers.",
    "Suggest Potential Research Topics": "e.g., Propose follow-up MSc thesis topics addressing the limitations in these papers.",
    "Explain Mathematical Equation": "Paste an equation or LaTeX formula (e.g., Attention(Q, K, V) = softmax(QK^T / sqrt(d_k))V)...",
    "Explain Research Findings": "e.g., Summarize and interpret the main quantitative improvements and ablation results.",
}

user_input = st.text_area(
    "Your request, concept, paragraph, or equation",
    placeholder=PLACEHOLDERS.get(mode, "Enter your research question or text..."),
    height=150,
    key="assistant_user_input",
)

if st.button("Run AI research assistant", type="primary", icon=":material/psychology:"):
    if not user_input.strip():
        st.warning("Please enter a topic, question, paragraph, or equation.")
    else:
        with st.spinner(f"Running '{mode}' with {model_name}..."):
            resp = assistant.assist(
                mode=mode,
                user_input=user_input,
                document_ids=selected_doc_ids if use_papers else None,
                model_name=model_name,
                top_k=int(st.session_state.rag_top_k),
            )
        st.session_state.latest_assistant_response = resp.model_dump()

if st.session_state.latest_assistant_response:
    res = st.session_state.latest_assistant_response
    render_fallback_notice(res.get("used_fallback", False), res.get("fallback_note", ""))

    if res.get("document_grounded_answer"):
        with st.container(border=True):
            st.markdown(":green-badge[Document-grounded analysis (from uploaded papers)]")
            st.markdown(res["document_grounded_answer"])

    if res.get("general_ai_explanation"):
        with st.container(border=True):
            st.markdown(":violet-badge[General AI knowledge & conceptual explanation]")
            st.markdown(res["general_ai_explanation"])

    cits = [Citation(**c) for c in res.get("citations", [])]
    if cits:
        render_citations(cits, expanded=False)

    combined_md = (
        f"# {res.get('mode', 'Assistant Output')}\n\n"
        f"**Query:** {res.get('query', '')}\n\n"
        + (f"## Document-Grounded Analysis\n{res['document_grounded_answer']}\n\n" if res.get("document_grounded_answer") else "")
        + (f"## General AI Knowledge & Explanation\n{res['general_ai_explanation']}\n" if res.get("general_ai_explanation") else "")
    )
    st.download_button(
        "Download output as Markdown",
        data=combined_md.encode("utf-8"),
        file_name="research_assistant_output.md",
        mime="text/markdown",
        icon=":material/download:",
    )
