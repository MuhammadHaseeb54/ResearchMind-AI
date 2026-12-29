"""Page 3 — Paper Library (Search, inspect, re-index, preview, and safely delete papers)."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import streamlit as st

from modules.pdf_extractor import PDFExtractor
from ui.state import get_rag_pipeline, get_repository, get_vector_store

repo = get_repository()
rag = get_rag_pipeline()
vector_store = get_vector_store(st.session_state.embedding_model)

st.caption("Manage all uploaded research papers, inspect extracted pages and sections, or re-index FAISS embeddings.")

col_s1, col_s2 = st.columns([3, 1])
with col_s1:
    search_q = st.text_input(
        "Search papers",
        placeholder="Filter by title, author, filename, or keyword...",
        label_visibility="collapsed",
    )
with col_s2:
    if st.button("Re-index all papers", icon=":material/refresh:", width="stretch"):
        with st.spinner("Re-indexing all documents in FAISS..."):
            total_chunks = rag.reindex_all_documents(
                chunk_size=st.session_state.chunk_size,
                chunk_overlap=st.session_state.chunk_overlap,
            )
        st.success(f"Re-indexed all library papers ({total_chunks} total chunks).", icon=":material/check_circle:")
        st.rerun()

docs = repo.list_documents(search_query=search_q)

if not docs:
    st.info(
        "No matching research papers found. Upload PDFs on the **Upload research papers** page.",
        icon=":material/library_books:",
    )
    st.stop()

table_df = pd.DataFrame(
    [
        {
            "ID": d.id,
            "Title": d.title,
            "Authors": d.authors or "—",
            "Year": d.publication_year or "—",
            "Pages": d.page_count,
            "Words": d.word_count,
            "Chunks": d.chunk_count,
            "OCR Pages": d.ocr_pages_count,
            "Indexed": "Yes" if d.is_indexed else "No",
            "Filename": d.filename,
        }
        for d in docs
    ]
)

st.dataframe(
    table_df,
    width="stretch",
    hide_index=True,
    alt="Library table of all uploaded research papers with metadata and vector indexing status",
)

st.subheader("Inspect or manage paper", icon=":material/search:")
doc_map = {f"#{d.id} — {d.title[:75]}": d for d in docs}
selected_key = st.selectbox("Choose a paper to inspect", options=list(doc_map.keys()))
doc = doc_map[selected_key]

a1, a2, a3, a4 = st.columns(4)
with a1:
    if st.button("Summarize this paper", icon=":material/summarize:", width="stretch"):
        st.session_state.selected_library_doc_id = doc.id
        st.switch_page("app_pages/summarization.py")
with a2:
    if st.button("Chat with this paper", icon=":material/chat:", width="stretch"):
        st.session_state.selected_library_doc_id = doc.id
        st.switch_page("app_pages/chat_with_paper.py")
with a3:
    if st.button("Re-index paper", icon=":material/refresh:", width="stretch"):
        with st.spinner("Re-chunking and indexing..."):
            n_chunks = rag.index_document(
                doc,
                chunk_size=st.session_state.chunk_size,
                chunk_overlap=st.session_state.chunk_overlap,
            )
        st.success(f"Indexed {n_chunks} chunks for '{doc.title}'.", icon=":material/check_circle:")
        st.rerun()
with a4:
    if st.button("Delete paper", icon=":material/delete:", width="stretch"):
        vector_store.delete_document(doc.id)
        repo.delete_document(doc.id, remove_file=True)
        st.toast(f"Deleted '{doc.title}' from database and FAISS.")
        st.rerun()

tab_overview, tab_pages, tab_pdf = st.tabs(["Metadata & sections", "Page-by-page text", "PDF viewer"])
with tab_overview:
    st.markdown(f"**Title:** {doc.title}")
    st.markdown(f"**Filename:** `{doc.filename}` ({doc.file_size_bytes / 1024:.1f} KB)")
    st.markdown(f"**Authors:** {doc.authors or 'Not specified'}")
    st.markdown(f"**Year:** {doc.publication_year or 'Not specified'}")
    if doc.abstract:
        st.markdown("**Abstract:**")
        st.write(doc.abstract)
    try:
        secs = json.loads(doc.sections_json or "[]")
    except json.JSONDecodeError:
        secs = []
    if secs:
        st.markdown("**Detected sections:**")
        for s in secs:
            st.markdown(f"- {s['heading']} *(pp. {s['start_page']}–{s['end_page']})*")

with tab_pages:
    pages = repo.get_document_pages(doc.id)
    if pages:
        p_num = st.slider("Page number", 1, len(pages), 1, key=f"lib_page_{doc.id}")
        p = pages[p_num - 1]
        st.caption(
            f"Page {p.page_number} · Section: {p.section_heading or 'Body'} · "
            f"{p.char_count} chars · {'OCR' if p.used_ocr else 'Native text'}"
        )
        st.text_area(
            "Page content",
            value=p.text,
            height=360,
            disabled=True,
            label_visibility="collapsed",
        )

with tab_pdf:
    pdf_path = Path(doc.stored_path)
    if pdf_path.exists():
        pv_page = st.number_input(
            "Render page",
            min_value=1,
            max_value=max(1, doc.page_count),
            value=1,
            step=1,
            key=f"lib_pdf_render_{doc.id}",
        )
        png = PDFExtractor.render_page_image(pdf_path, page_number=int(pv_page), dpi=135)
        st.image(
            png,
            caption=f"{doc.filename} — Page {pv_page}",
            alt=f"PDF page {pv_page} preview of {doc.title}",
            width="content",
        )
    else:
        st.warning("PDF file not found on disk.")
