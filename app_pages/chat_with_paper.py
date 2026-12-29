"""Page 5 — Chat with Research Paper (Single & Multi-Document RAG with Strict Page Citations)."""

from __future__ import annotations

import json

import streamlit as st

from services.schema_models import Citation
from ui.components import (
    render_api_status_banner,
    render_citations,
    render_fallback_notice,
    render_model_selector,
    render_multi_document_selector,
)
from ui.state import get_rag_pipeline, get_repository

repo = get_repository()
rag = get_rag_pipeline()
docs = repo.list_documents()

st.caption(
    "Ask questions across one or multiple uploaded research papers. Every grounded answer displays "
    "supporting page numbers and verbatim source excerpts retrieved from FAISS."
)
render_api_status_banner()

if not docs:
    st.info(
        "Upload and index at least one PDF in **Upload research papers** to start chatting with your papers.",
        icon=":material/upload_file:",
    )
    st.stop()

indexed_docs = [d for d in docs if d.is_indexed]
if not indexed_docs:
    st.warning(
        "Your uploaded papers are not indexed in FAISS yet. Click below to index them now.",
        icon=":material/warning:",
    )
    if st.button("Index all papers now", type="primary", icon=":material/refresh:"):
        with st.spinner("Chunking and generating semantic embeddings..."):
            n = rag.reindex_all_documents(
                chunk_size=st.session_state.chunk_size,
                chunk_overlap=st.session_state.chunk_overlap,
            )
        st.success(f"Indexed {n} chunks across your library.")
        st.rerun()
    st.stop()

# ------------------------------------------------------------------
# Session & Scope Configuration Bar
# ------------------------------------------------------------------
with st.container(border=True):
    c1, c2, c3 = st.columns([2, 1, 1])
    with c1:
        selected_docs = render_multi_document_selector(
            indexed_docs,
            label="Documents in chat scope (single or multi-paper QA)",
            key="chat_doc_scope",
            default_count=1,
        )
    with c2:
        model_name = render_model_selector(key="chat_model_select")
    with c3:
        top_k = st.slider(
            "Retrieved passages (top-k)",
            min_value=2,
            max_value=12,
            value=int(st.session_state.rag_top_k),
            key="chat_top_k",
        )

    sessions = repo.list_chat_sessions(limit=25)
    sc1, sc2, sc3 = st.columns([2, 1, 1])
    with sc1:
        if sessions:
            sess_map = {f"#{s.id} · {s.title}": s.id for s in sessions}
            labels = list(sess_map.keys())
            active_id = st.session_state.active_chat_session_id
            default_idx = next(
                (i for i, s in enumerate(sessions) if s.id == active_id), 0
            )
            chosen_lbl = st.selectbox(
                "Chat session",
                options=labels,
                index=default_idx,
                key="chat_session_selector",
            )
            st.session_state.active_chat_session_id = sess_map[chosen_lbl]
        else:
            st.caption("No saved chat sessions yet — one will be created automatically when you ask a question.")
    with sc2:
        if st.button("New chat session", icon=":material/chat:", width="stretch"):
            scope_title = (
                selected_docs[0].title[:45]
                if len(selected_docs) == 1
                else f"Multi-paper chat ({len(selected_docs)} docs)"
            )
            new_sess = repo.create_chat_session(
                title=scope_title or "Research Chat",
                document_ids=[d.id for d in selected_docs],
                model_name=model_name,
            )
            st.session_state.active_chat_session_id = new_sess.id
            st.rerun()
    with sc3:
        if st.session_state.active_chat_session_id and st.button(
            "Delete session", icon=":material/delete:", width="stretch"
        ):
            repo.delete_chat_session(st.session_state.active_chat_session_id)
            st.session_state.active_chat_session_id = None
            st.rerun()

if not selected_docs:
    st.warning("Select at least one indexed paper above to ask questions.")
    st.stop()

# Ensure an active chat session exists
if st.session_state.active_chat_session_id is None:
    scope_title = (
        selected_docs[0].title[:45]
        if len(selected_docs) == 1
        else f"Multi-paper chat ({len(selected_docs)} docs)"
    )
    created = repo.create_chat_session(
        title=scope_title,
        document_ids=[d.id for d in selected_docs],
        model_name=model_name,
    )
    st.session_state.active_chat_session_id = created.id

session_id = st.session_state.active_chat_session_id
history_rows = repo.get_chat_messages(session_id)

# ------------------------------------------------------------------
# Render Conversation History
# ------------------------------------------------------------------
for msg in history_rows:
    with st.chat_message(msg.role):
        st.markdown(msg.content)
        if msg.role == "assistant":
            try:
                raw_cits = json.loads(msg.citations_json or "[]")
                cits = [Citation(**c) for c in raw_cits]
            except Exception:
                cits = []
            if cits:
                render_citations(cits, expanded=False)

# ------------------------------------------------------------------
# Suggestion Chips when session is empty
# ------------------------------------------------------------------
SUGGESTED_QUESTIONS = [
    "What is the main objective of this paper?",
    "Which methodology is used?",
    "What dataset was used?",
    "Explain the proposed algorithm.",
    "What are the major findings?",
    "What limitations are identified?",
    "What is the contribution of this paper?",
]

queued_prompt = None
if not history_rows:
    st.caption("Suggested research questions:")
    picked = st.pills(
        "Suggested questions",
        options=SUGGESTED_QUESTIONS,
        label_visibility="collapsed",
        key="rag_suggestion_pills",
    )
    if picked:
        queued_prompt = picked

typed_prompt = st.chat_input(
    "Ask a question about the selected research paper(s)...",
    submit_mode="disable",
)
user_question = typed_prompt or queued_prompt

if user_question:
    repo.add_chat_message(
        session_id=session_id,
        role="user",
        content=user_question,
    )
    with st.chat_message("user"):
        st.markdown(user_question)

    with st.chat_message("assistant"):
        with st.status(":shimmer[Retrieving passages and generating cited answer]", type="compact") as status:
            history_dicts = [{"role": m.role, "content": m.content} for m in history_rows]
            rag_answer = rag.answer_question(
                user_question,
                document_ids=[d.id for d in selected_docs],
                chat_history=history_dicts,
                model_name=model_name,
                top_k=top_k,
                min_similarity=float(st.session_state.rag_min_similarity),
            )
            status.update(
                label=f"Retrieved {len(rag_answer.citations)} supporting passage(s)",
                state="complete",
            )

        render_fallback_notice(rag_answer.used_fallback, rag_answer.fallback_note)
        if not rag_answer.sufficient_context:
            st.markdown(":orange-badge[Insufficient evidence in selected documents]")
        else:
            st.markdown(":green-badge[Document-grounded RAG response]")

        st.markdown(rag_answer.answer)
        if rag_answer.citations:
            render_citations(rag_answer.citations, expanded=True)

    repo.add_chat_message(
        session_id=session_id,
        role="assistant",
        content=rag_answer.answer,
        citations=[c.model_dump() for c in rag_answer.citations],
        model_name=rag_answer.model_name,
        grounded=rag_answer.sufficient_context,
    )
    if queued_prompt:
        st.rerun()
