"""Reusable native Streamlit UI components for ResearchMind AI."""

from __future__ import annotations

from typing import List, Optional, Sequence

import streamlit as st

from config.settings import MODEL_REGISTRY
from database.models import Document
from services.schema_models import Citation
from ui.state import get_configured_llm_service


def render_model_selector(key: str = "model_select", label: str = "AI model") -> str:
    """Reusable model selector preserving all 3 original models plus modern HF models."""
    model_names = list(MODEL_REGISTRY.keys())
    current = st.session_state.get("active_model", model_names[0])
    idx = model_names.index(current) if current in model_names else 0
    selected = st.selectbox(
        label,
        options=model_names,
        index=idx,
        key=key,
        help="Includes original Zephyr-7B, Flan-T5, and Mistral-7B models alongside newer HF Inference models.",
    )
    st.session_state.active_model = selected
    return selected


def render_api_status_banner() -> None:
    """Display subtle status if HuggingFace API token is missing (never exposes token)."""
    llm = get_configured_llm_service()
    if not llm.has_api_token:
        st.info(
            "HuggingFace API token is not set. PDF upload, OCR, FAISS semantic search, and local extractive "
            "analysis work offline; add `HUGGINGFACEHUB_API_TOKEN` in `.env` or **Settings** for full generative LLM synthesis.",
            icon=":material/info:",
        )


def render_fallback_notice(used_fallback: bool, fallback_note: str) -> None:
    """Transparently notify the user whenever local extractive fallback was used."""
    if used_fallback:
        st.warning(
            f"**Local extractive fallback active:** {fallback_note or 'Remote HuggingFace model was unavailable.'}",
            icon=":material/warning:",
        )


def render_document_selector(
    documents: Sequence[Document],
    *,
    label: str = "Select research paper",
    key: str = "doc_selector",
) -> Optional[Document]:
    """Single-paper selectbox formatted cleanly with title, year, and page count."""
    if not documents:
        st.info(
            "No research papers uploaded yet. Upload one or more PDFs in **Upload Research Papers** to begin.",
            icon=":material/upload_file:",
        )
        return None

    doc_map = {
        f"{d.title[:75]} ({d.page_count}p · #{d.id})": d for d in documents
    }
    labels = list(doc_map.keys())
    chosen_label = st.selectbox(label, options=labels, key=key)
    return doc_map[chosen_label]


def render_multi_document_selector(
    documents: Sequence[Document],
    *,
    label: str = "Select research papers",
    key: str = "multi_doc_selector",
    default_count: int = 2,
) -> List[Document]:
    """Multi-paper selector returning selected Document instances."""
    if not documents:
        st.info(
            "No research papers uploaded yet. Upload PDFs in **Upload Research Papers** first.",
            icon=":material/upload_file:",
        )
        return []

    doc_map = {
        f"{d.title[:65]} ({d.page_count}p · #{d.id})": d for d in documents
    }
    labels = list(doc_map.keys())
    default_vals = labels[: min(default_count, len(labels))]
    chosen = st.multiselect(label, options=labels, default=default_vals, key=key)
    return [doc_map[lbl] for lbl in chosen]


def render_citations(citations: Sequence[Citation], expanded: bool = False) -> None:
    """Display verifiable page-level source citations with passage excerpts."""
    if not citations:
        return

    unique_pages = sorted({(c.filename, c.page_number) for c in citations})
    page_badges = " ".join(f":blue-badge[{fn} · p. {pg}]" for fn, pg in unique_pages[:8])
    st.markdown(f"**Supporting sources:** {page_badges}")

    with st.expander(
        f"Inspect {len(citations)} supporting passage(s)",
        expanded=expanded,
        icon=":material/menu_book:",
    ):
        for idx, cit in enumerate(citations, start=1):
            sec = f" · {cit.section_heading}" if cit.section_heading else ""
            with st.container(border=True):
                st.markdown(
                    f"**{idx}. {cit.filename}** — :blue-badge[Page {cit.page_number}] "
                    f":gray-badge[Similarity {cit.score:.2f}]{sec}"
                )
                st.caption(cit.excerpt)


def render_sidebar_status() -> None:
    """Compact status footer inside the sidebar showing token & model state."""
    llm = get_configured_llm_service()
    with st.sidebar:
        st.space("small")
        with st.container(border=True):
            st.caption("Platform status")
            if llm.has_api_token:
                st.markdown(":green-badge[HF API connected]")
            else:
                st.markdown(":orange-badge[Offline extractive mode]")
            st.caption(f"Model: `{st.session_state.get('active_model', 'Zephyr-7B')}`")
            st.caption("Switch Light / Dark theme from the top-right **⋮ → Settings** menu.")
