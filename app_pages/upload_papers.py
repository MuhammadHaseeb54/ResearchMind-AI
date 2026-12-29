"""Page 2 — Upload Research Papers (Multi-PDF drag-and-drop, validation, dedup, OCR, indexing, preview)."""

from __future__ import annotations

import json
from pathlib import Path

import streamlit as st

from config.settings import get_settings
from modules.pdf_extractor import PDFExtractor
from ui.state import get_document_processor, get_rag_pipeline, get_repository

settings = get_settings()
processor = get_document_processor()
rag = get_rag_pipeline()
repo = get_repository()

st.caption(
    f"Upload one or more academic PDF papers (up to {settings.max_file_size_mb} MB each). "
    "Documents are validated, deduplicated via SHA-256 hash, extracted page-by-page with optional OCR, "
    "and indexed into persistent FAISS storage."
)

col_opts1, col_opts2, col_opts3 = st.columns(3)
with col_opts1:
    enable_ocr = st.toggle(
        "Enable OCR for scanned pages",
        value=True,
        help="Automatically runs RapidOCR on pages with very little selectable text.",
    )
with col_opts2:
    auto_index = st.toggle(
        "Auto-index into FAISS vector store",
        value=True,
        help="Chunks and embeds pages immediately so you can chat with the paper right away.",
    )
with col_opts3:
    st.caption(f"OCR backend: `{processor.ocr_processor.backend_name}`")
    st.caption(f"Chunking: `{st.session_state.chunk_size}` chars / `{st.session_state.chunk_overlap}` overlap")

uploaded_files = st.file_uploader(
    "Drag and drop research paper PDFs",
    type=["pdf"],
    accept_multiple_files=True,
    help="Multiple academic PDFs can be uploaded and processed in one batch.",
)

if uploaded_files:
    st.caption(f"{len(uploaded_files)} file(s) staged for processing.")
    if st.button(
        f"Process {len(uploaded_files)} uploaded PDF(s)",
        type="primary",
        icon=":material/upload_file:",
    ):
        processed_docs = []
        for idx, up_file in enumerate(uploaded_files, start=1):
            with st.container(border=True):
                st.markdown(f"**[{idx}/{len(uploaded_files)}] {up_file.name}**")
                pbar = st.progress(0.0, text="Starting ingestion...")

                def _cb(pct: float, msg: str, bar=pbar):
                    bar.progress(min(max(pct, 0.0), 1.0), text=msg)

                file_bytes = up_file.getvalue()
                index_fn = (
                    (
                        lambda doc: rag.index_document(
                            doc,
                            chunk_size=st.session_state.chunk_size,
                            chunk_overlap=st.session_state.chunk_overlap,
                        )
                    )
                    if auto_index
                    else None
                )

                result = processor.process_upload(
                    file_bytes=file_bytes,
                    filename=up_file.name,
                    enable_ocr=enable_ocr,
                    index_callback=index_fn,
                    progress_callback=_cb,
                )

                if result.error:
                    st.error(result.error, icon=":material/warning:")
                elif result.is_duplicate:
                    st.warning(result.message, icon=":material/info:")
                    if result.document:
                        processed_docs.append(result.document)
                else:
                    st.success(result.message, icon=":material/check_circle:")
                    if result.document:
                        processed_docs.append(result.document)
                        if result.ocr_pages_processed:
                            st.caption(
                                f"OCR applied to {result.ocr_pages_processed} scanned page(s)."
                            )

        if processed_docs:
            st.session_state["last_uploaded_doc_id"] = processed_docs[-1].id

# ------------------------------------------------------------------
# Immediate Document & Extracted Text Preview
# ------------------------------------------------------------------
docs = repo.list_documents()
if docs:
    st.subheader("Document and extracted text preview", icon=":material/article:")
    default_id = st.session_state.get("last_uploaded_doc_id")
    doc_labels = [f"{d.title[:70]} ({d.page_count}p · #{d.id})" for d in docs]
    default_idx = next((i for i, d in enumerate(docs) if d.id == default_id), 0)
    chosen_lbl = st.selectbox("Select paper to inspect", options=doc_labels, index=default_idx)
    preview_doc = docs[doc_labels.index(chosen_lbl)]
    pages = repo.get_document_pages(preview_doc.id)

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Pages", preview_doc.page_count)
    m2.metric("Words", f"{preview_doc.word_count:,}")
    m3.metric("Indexed chunks", preview_doc.chunk_count)
    m4.metric("OCR pages", preview_doc.ocr_pages_count)

    tab_meta, tab_visual, tab_text, tab_sections = st.tabs(
        ["Metadata", "PDF page preview", "Extracted text preview", "Detected sections"]
    )

    with tab_meta:
        st.markdown(f"**Title:** {preview_doc.title}")
        st.markdown(f"**Authors:** {preview_doc.authors or 'Not specified in PDF metadata'}")
        st.markdown(f"**Publication year:** {preview_doc.publication_year or 'Not specified'}")
        st.markdown(f"**Keywords:** {preview_doc.keywords or 'Not specified'}")
        st.markdown(f"**SHA-256 hash:** `{preview_doc.file_hash[:24]}...`")
        if preview_doc.abstract:
            st.markdown("**Abstract:**")
            st.write(preview_doc.abstract)

    with tab_visual:
        pdf_path = Path(preview_doc.stored_path)
        if pdf_path.exists():
            page_num = st.number_input(
                "Page number to render",
                min_value=1,
                max_value=max(1, preview_doc.page_count),
                value=1,
                step=1,
                key="upload_preview_page",
            )
            try:
                img_bytes = PDFExtractor.render_page_image(pdf_path, page_number=int(page_num), dpi=135)
                st.image(
                    img_bytes,
                    caption=f"{preview_doc.filename} — Page {page_num}",
                    alt=f"Rendered preview of page {page_num} from {preview_doc.filename}",
                    width="content",
                )
            except Exception as exc:
                st.error(f"Could not render page preview: {exc}")
        else:
            st.warning("Original PDF file is no longer present on disk.")

    with tab_text:
        if pages:
            sel_page = st.selectbox(
                "Select page",
                options=[p.page_number for p in pages],
                format_func=lambda n: f"Page {n}",
                key="upload_text_page",
            )
            page_obj = next(p for p in pages if p.page_number == sel_page)
            ocr_tag = ":orange-badge[OCR extracted]" if page_obj.used_ocr else ":green-badge[Native text]"
            st.markdown(f"**Section:** {page_obj.section_heading or 'Body'} {ocr_tag}")
            st.text_area(
                "Extracted page text",
                value=page_obj.text,
                height=340,
                disabled=True,
                label_visibility="collapsed",
            )

    with tab_sections:
        try:
            sections = json.loads(preview_doc.sections_json or "[]")
        except json.JSONDecodeError:
            sections = []
        if sections:
            for sec in sections:
                st.markdown(
                    f"- **{sec.get('heading', 'Section')}** "
                    f":gray-badge[Pages {sec.get('start_page')}–{sec.get('end_page')}]"
                )
        else:
            st.caption("No explicit section headings were detected.")
