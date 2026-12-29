"""Complete Retrieval-Augmented Generation (RAG) pipeline with strict page citations."""

from __future__ import annotations

import re
from typing import Dict, List, Optional, Sequence, Tuple

from config.logging_config import get_logger
from config.settings import AppSettings, get_settings
from database.models import Document
from database.repository import ResearchRepository
from modules.text_chunker import TextChunker
from modules.vector_store import FAISSVectorStore, RetrievedChunk
from prompts.templates import RAG_QA_PROMPT
from services.llm_service import LLMService
from services.schema_models import Citation, RAGAnswer

logger = get_logger("rag_pipeline")


class RAGPipeline:
    """Orchestrates indexing, semantic retrieval, context construction, LLM QA, and citation mapping."""

    def __init__(
        self,
        *,
        repository: ResearchRepository,
        vector_store: FAISSVectorStore,
        llm_service: LLMService,
        settings: Optional[AppSettings] = None,
    ) -> None:
        self.repository = repository
        self.vector_store = vector_store
        self.llm_service = llm_service
        self.settings = settings or get_settings()

    def index_document(
        self,
        document: Document,
        *,
        chunk_size: Optional[int] = None,
        chunk_overlap: Optional[int] = None,
    ) -> int:
        """Chunk a persisted document's pages and index them in FAISS."""
        pages = self.repository.get_document_pages(document.id)
        if not pages:
            return 0

        chunker = TextChunker(
            chunk_size=chunk_size or self.settings.chunk_size,
            chunk_overlap=chunk_overlap or self.settings.chunk_overlap,
        )
        chunks = chunker.chunk_pages(
            document_id=document.id,
            filename=document.filename,
            paper_title=document.title,
            pages=pages,
        )
        count = self.vector_store.add_chunks(chunks)
        self.repository.mark_document_indexed(document.id, count)
        logger.info("Indexed document #%d ('%s') with %d chunks.", document.id, document.title, count)
        return count

    def reindex_all_documents(
        self, *, chunk_size: Optional[int] = None, chunk_overlap: Optional[int] = None
    ) -> int:
        """Rebuild chunks and embeddings for every document in the database."""
        total = 0
        for doc in self.repository.list_documents():
            total += self.index_document(
                doc, chunk_size=chunk_size, chunk_overlap=chunk_overlap
            )
        return total

    def retrieve(
        self,
        question: str,
        *,
        document_ids: Optional[Sequence[int]] = None,
        top_k: Optional[int] = None,
        min_similarity: Optional[float] = None,
    ) -> List[RetrievedChunk]:
        """Search FAISS for relevant passages matching the question."""
        k = top_k or self.settings.rag_top_k
        threshold = (
            self.settings.rag_min_similarity if min_similarity is None else min_similarity
        )
        return self.vector_store.search(
            question,
            top_k=k,
            document_ids=document_ids,
            min_similarity=threshold,
        )

    @staticmethod
    def _build_citations(retrieved: Sequence[RetrievedChunk]) -> List[Citation]:
        citations: List[Citation] = []
        for item in retrieved:
            c = item.chunk
            excerpt = c.text.strip().replace("\n", " ")
            if len(excerpt) > 360:
                excerpt = excerpt[:357].rstrip() + "..."
            citations.append(
                Citation(
                    document_id=c.document_id,
                    filename=c.filename,
                    paper_title=c.paper_title,
                    page_number=c.page_number,
                    section_heading=c.section_heading,
                    excerpt=excerpt,
                    score=round(item.score, 4),
                )
            )
        return citations

    @staticmethod
    def _format_context(retrieved: Sequence[RetrievedChunk], max_chars: int = 8000) -> str:
        blocks: List[str] = []
        total_len = 0
        for idx, item in enumerate(retrieved, start=1):
            c = item.chunk
            sec_label = f" | Section: {c.section_heading}" if c.section_heading else ""
            header = f"[Source {idx}: {c.filename}, p. {c.page_number}{sec_label} (relevance={item.score:.2f})]"
            block = f"{header}\n{c.text.strip()}"
            if total_len + len(block) > max_chars and blocks:
                break
            blocks.append(block)
            total_len += len(block)
        return "\n\n---\n\n".join(blocks)

    @staticmethod
    def _format_history(history: Optional[Sequence[Dict[str, str]]], max_turns: int = 6) -> str:
        if not history:
            return "None"
        recent = list(history)[-max_turns:]
        lines = []
        for msg in recent:
            role = "User" if msg.get("role") == "user" else "Assistant"
            content = (msg.get("content") or "").strip()[:500]
            lines.append(f"{role}: {content}")
        return "\n".join(lines)

    @staticmethod
    def _build_extractive_fallback(question: str, citations: Sequence[Citation]) -> str:
        """Sentence-ranked, passage-grounded extractive response when remote LLM is unavailable."""
        q_tokens = {
            tok
            for tok in re.findall(r"[a-z0-9][a-z0-9\-\.]*", (question or "").lower())
            if len(tok) >= 2
        }
        ranked_sentences: List[Tuple[float, str, Citation]] = []
        for cit in citations:
            sents = re.split(r"(?<=[.!?])\s+", cit.excerpt)
            for sent in sents:
                s = sent.strip()
                if len(s) < 20:
                    continue
                s_tokens = set(re.findall(r"[a-z0-9][a-z0-9\-\.]*", s.lower()))
                overlap = len(q_tokens & s_tokens) / max(1, len(q_tokens))
                rank_score = cit.score * 0.65 + overlap * 0.35
                ranked_sentences.append((rank_score, s, cit))

        ranked_sentences.sort(key=lambda x: x[0], reverse=True)
        lines = [
            f"*(Remote HuggingFace LLM is not active — showing top verified passages from your uploaded paper(s) for: \"{question}\")*\n"
        ]
        seen: set = set()
        shown = 0
        for _, sent, cit in ranked_sentences:
            norm = sent.lower()[:80]
            if norm in seen:
                continue
            seen.add(norm)
            sec = f" · {cit.section_heading}" if cit.section_heading else ""
            lines.append(
                f"- {sent} **[{cit.filename}, p. {cit.page_number}{sec}]** *(relevance {cit.score:.2f})*"
            )
            shown += 1
            if shown >= 4:
                break

        if shown == 0:
            for idx, cit in enumerate(citations[:3], start=1):
                lines.append(
                    f"{idx}. **[{cit.filename}, p. {cit.page_number}]** (relevance {cit.score:.2f}):\n"
                    f"   > {cit.excerpt}\n"
                )
        return "\n".join(lines)

    @staticmethod
    def verify_inline_citations(
        answer_text: str, citations: Sequence[Citation]
    ) -> Tuple[str, List[str]]:
        """Verify every inline [filename, p. X] citation against retrieved chunks; flag any fabricated page."""
        valid_pairs = {(c.filename.lower(), c.page_number) for c in citations}
        valid_pages = {c.page_number for c in citations}
        unverified: List[str] = []

        pattern = re.compile(r"\[([^\[\],]+?),\s*p\.?\s*(\d+)\]", re.IGNORECASE)
        for match in pattern.finditer(answer_text):
            cited_file = match.group(1).strip().lower()
            cited_page = int(match.group(2))
            if (cited_file, cited_page) not in valid_pairs and cited_page not in valid_pages:
                unverified.append(match.group(0))

        cleaned_answer = answer_text
        if unverified:
            for bad in set(unverified):
                cleaned_answer = cleaned_answer.replace(bad, "[unverified citation removed]")
            logger.warning("Stripped unverified LLM citation(s): %s", unverified)
        return cleaned_answer, unverified

    def answer_question(
        self,
        question: str,
        *,
        document_ids: Optional[Sequence[int]] = None,
        chat_history: Optional[Sequence[Dict[str, str]]] = None,
        model_name: Optional[str] = None,
        top_k: Optional[int] = None,
        min_similarity: Optional[float] = None,
        temperature: float = 0.2,
    ) -> RAGAnswer:
        """Retrieve relevant document chunks and generate a grounded, page-cited answer."""
        cleaned_q = (question or "").strip()
        if not cleaned_q:
            return RAGAnswer(
                question="",
                answer="Please enter a question about your uploaded research papers.",
                sufficient_context=False,
                model_name=model_name or self.settings.default_llm_model,
            )

        retrieved = self.retrieve(
            cleaned_q,
            document_ids=document_ids,
            top_k=top_k,
            min_similarity=min_similarity,
        )

        if not retrieved:
            return RAGAnswer(
                question=cleaned_q,
                answer=(
                    "The answer could not be established from the provided documents. "
                    "No sufficiently relevant passages were found in the selected paper(s). "
                    "Try rephrasing your question, selecting additional documents, or lowering "
                    "the retrieval similarity threshold in Settings."
                ),
                citations=[],
                sufficient_context=False,
                model_name=model_name or self.settings.default_llm_model,
            )

        citations = self._build_citations(retrieved)
        spec = self.llm_service.get_model_spec(model_name or self.settings.default_llm_model)
        context_text = self._format_context(
            retrieved, max_chars=max(2200, int(spec.max_context_chars * 0.7))
        )
        history_text = self._format_history(chat_history)

        prompt = RAG_QA_PROMPT.format(
            context=context_text,
            chat_history=history_text,
            question=cleaned_q,
        )

        llm_result = self.llm_service.generate(
            prompt,
            model_name=model_name,
            temperature=temperature,
            fallback_fn=lambda: self._build_extractive_fallback(cleaned_q, citations),
        )

        verified_answer, _ = self.verify_inline_citations(llm_result.text, citations)
        low_ans = verified_answer.lower()
        insufficient_markers = (
            "do not contain sufficient information",
            "could not be established from the provided documents",
            "not mentioned in the provided",
        )
        sufficient = not any(m in low_ans for m in insufficient_markers)

        return RAGAnswer(
            question=cleaned_q,
            answer=verified_answer,
            citations=citations,
            sufficient_context=sufficient,
            model_name=llm_result.model_name,
            used_fallback=llm_result.used_fallback,
            fallback_note=llm_result.fallback_reason,
        )
