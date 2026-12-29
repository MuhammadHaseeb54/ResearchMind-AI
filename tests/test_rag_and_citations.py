"""Tests for RAG retrieval relevance, citation page accuracy, unanswerable refusal, and offline fallback."""

from __future__ import annotations

from modules.rag_pipeline import RAGPipeline
from services.llm_service import LLMService
from tests.sample_dataset import EVAL_QA_DATASET


def test_rag_citation_mapping_and_eval_dataset(ingested_workspace):
    rag = ingested_workspace["rag"]
    doc_map = {
        "paper_a": ingested_workspace["doc_a"],
        "paper_b": ingested_workspace["doc_b"],
    }

    for case in EVAL_QA_DATASET:
        doc = doc_map[case["paper"]]
        answer = rag.answer_question(
            case["question"],
            document_ids=[doc.id],
            top_k=3,
            min_similarity=0.05,
        )
        assert answer.sufficient_context is True
        assert answer.citations, f"No citations returned for: {case['question']}"
        retrieved_pages = {c.page_number for c in answer.citations}
        assert any(
            ep in retrieved_pages for ep in case["expected_pages"]
        ), f"Expected one of {case['expected_pages']}, got {retrieved_pages} for {case['question']}"
        # Every citation must belong strictly to the queried document
        assert all(c.document_id == doc.id for c in answer.citations)
        assert all(c.filename == doc.filename for c in answer.citations)


def test_rag_refuses_unanswerable_question_without_fabricating_citations(ingested_workspace):
    rag = ingested_workspace["rag"]
    doc_a = ingested_workspace["doc_a"]

    ans = rag.answer_question(
        "What is the recipe for chocolate lava cake in Antarctica?",
        document_ids=[doc_a.id],
        top_k=3,
        min_similarity=0.25,
    )
    assert ans.sufficient_context is False
    assert ans.citations == []
    assert "could not be established" in ans.answer.lower()


def test_rag_offline_extractive_fallback_when_no_token(ingested_workspace):
    settings = ingested_workspace["settings"]
    offline_llm = LLMService(settings=settings, api_token="")
    rag = RAGPipeline(
        repository=ingested_workspace["repo"],
        vector_store=ingested_workspace["store"],
        llm_service=offline_llm,
        settings=settings,
    )
    doc_a = ingested_workspace["doc_a"]

    ans = rag.answer_question(
        "What ROUGE-1 score did SparseGraphFormer achieve?",
        document_ids=[doc_a.id],
        top_k=3,
        min_similarity=0.05,
    )
    assert ans.used_fallback is True
    assert ans.citations
    assert "paper_a.pdf" in ans.answer
