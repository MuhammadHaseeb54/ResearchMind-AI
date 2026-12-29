"""Page 11 — Settings (API credentials, LLM parameters, RAG & embedding configuration, system diagnostics)."""

from __future__ import annotations

import streamlit as st

from config.settings import EMBEDDING_MODELS, MODEL_REGISTRY, get_settings
from ui.state import (
    get_configured_llm_service,
    get_document_processor,
    get_rag_pipeline,
    get_repository,
    get_vector_store,
)

settings = get_settings()
llm_service = get_configured_llm_service()
repo = get_repository()
processor = get_document_processor()
vector_store = get_vector_store(st.session_state.embedding_model)

st.caption(
    "Configure HuggingFace Inference API credentials, default models, chunking, RAG retrieval parameters, "
    "and inspect database & FAISS storage health."
)

# ------------------------------------------------------------------
# 1. HuggingFace API Token (session-only, never persisted in plaintext UI/logs)
# ------------------------------------------------------------------
with st.container(border=True):
    st.subheader("HuggingFace API authentication", icon=":material/settings:")
    if llm_service.has_api_token:
        st.markdown(":green-badge[Token active] HuggingFace Inference API token is configured.")
    else:
        st.markdown(":orange-badge[No token configured] Add `HUGGINGFACEHUB_API_TOKEN` in `.env` or set it for this session below.")

    with st.form("hf_token_form"):
        token_input = st.text_input(
            "Session HuggingFace API token (stored in memory only, never logged)",
            type="password",
            placeholder="hf_...",
            help="For permanent setup, place HUGGINGFACEHUB_API_TOKEN=... in your local .env file.",
        )
        submitted_tok = st.form_submit_button("Apply token for this session", type="primary")
        if submitted_tok:
            if token_input.strip():
                st.session_state.runtime_hf_token = token_input.strip()
                llm_service.set_api_token(token_input.strip())
                st.success("Session HuggingFace API token applied.", icon=":material/check_circle:")
                st.rerun()
            else:
                st.warning("Please enter a non-empty token.")

# ------------------------------------------------------------------
# 2. LLM & Model Settings
# ------------------------------------------------------------------
with st.container(border=True):
    st.subheader("LLM and generation settings", icon=":material/auto_awesome:")
    model_names = list(MODEL_REGISTRY.keys())
    cur_idx = model_names.index(st.session_state.active_model) if st.session_state.active_model in model_names else 0
    selected_model = st.selectbox("Default LLM model", options=model_names, index=cur_idx)
    spec = MODEL_REGISTRY[selected_model]
    st.caption(f"Repo ID: `{spec.repo_id}` · {spec.description}")

    col_t, col_m = st.columns(2)
    with col_t:
        temp = st.slider(
            "Temperature",
            min_value=0.05,
            max_value=1.0,
            value=float(st.session_state.llm_temperature),
            step=0.05,
        )
    with col_m:
        max_tokens = st.slider(
            "Max new tokens",
            min_value=256,
            max_value=2048,
            value=int(st.session_state.llm_max_new_tokens),
            step=64,
        )

    if st.button("Save LLM settings", icon=":material/save:"):
        st.session_state.active_model = selected_model
        st.session_state.llm_temperature = temp
        st.session_state.llm_max_new_tokens = max_tokens
        st.toast("LLM settings updated.")

# ------------------------------------------------------------------
# 3. Chunking, Embeddings & FAISS RAG Configuration
# ------------------------------------------------------------------
with st.container(border=True):
    st.subheader("Chunking, embeddings, and RAG retrieval", icon=":material/science:")
    emb_labels = list(EMBEDDING_MODELS.keys())
    emb_values = list(EMBEDDING_MODELS.values())
    cur_emb_idx = (
        emb_values.index(st.session_state.embedding_model)
        if st.session_state.embedding_model in emb_values
        else 0
    )
    chosen_emb_label = st.selectbox("Sentence-Transformers embedding model", options=emb_labels, index=cur_emb_idx)
    chosen_emb_repo = EMBEDDING_MODELS[chosen_emb_label]

    r1, r2, r3, r4 = st.columns(4)
    with r1:
        chunk_size = st.number_input(
            "Chunk size (chars)", min_value=300, max_value=3000, value=int(st.session_state.chunk_size), step=100
        )
    with r2:
        chunk_overlap = st.number_input(
            "Chunk overlap (chars)", min_value=0, max_value=800, value=int(st.session_state.chunk_overlap), step=50
        )
    with r3:
        top_k = st.number_input(
            "Default top-k", min_value=1, max_value=15, value=int(st.session_state.rag_top_k), step=1
        )
    with r4:
        min_sim = st.slider(
            "Min similarity",
            min_value=0.0,
            max_value=0.8,
            value=float(st.session_state.rag_min_similarity),
            step=0.02,
        )

    b1, b2 = st.columns(2)
    with b1:
        if st.button("Apply RAG settings", icon=":material/save:"):
            if int(chunk_overlap) >= int(chunk_size):
                st.error("Chunk overlap must be smaller than chunk size.")
            else:
                st.session_state.embedding_model = chosen_emb_repo
                st.session_state.chunk_size = int(chunk_size)
                st.session_state.chunk_overlap = int(chunk_overlap)
                st.session_state.rag_top_k = int(top_k)
                st.session_state.rag_min_similarity = float(min_sim)
                st.toast("RAG settings updated.")
    with b2:
        if st.button("Rebuild FAISS index for all papers", icon=":material/refresh:"):
            rag = get_rag_pipeline()
            with st.spinner("Re-chunking and rebuilding FAISS index..."):
                total = rag.reindex_all_documents(
                    chunk_size=st.session_state.chunk_size,
                    chunk_overlap=st.session_state.chunk_overlap,
                )
            st.success(f"Rebuilt FAISS vector store with {total} chunks.", icon=":material/check_circle:")

# ------------------------------------------------------------------
# 4. System & Storage Diagnostics
# ------------------------------------------------------------------
with st.container(border=True):
    st.subheader("System and storage diagnostics", icon=":material/analytics:")
    v_stats = vector_store.stats()
    d_stats = repo.get_dashboard_stats()
    d1, d2, d3, d4 = st.columns(4)
    d1.metric("SQLite documents", d_stats["total_documents"])
    d2.metric("FAISS vectors", v_stats["total_chunks"])
    d3.metric("Vector dim", v_stats["dimension"])
    d4.metric("OCR backend", processor.ocr_processor.backend_name)

    st.caption(f"Embedding backend: `{vector_store.embedding_manager.backend_info}`")
    st.caption(f"Database URL: `{settings.database_url}`")
    st.caption(f"Vector store path: `{vector_store.store_dir}`")
    st.caption(f"Uploads directory: `{settings.uploads_dir}`")
    st.caption(f"Exports directory: `{settings.exports_dir}`")
