"""Pytest fixtures for isolated, repeatable testing of ResearchMind AI."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Sequence

import numpy as np
import pytest

from config.settings import AppSettings
from database.repository import ResearchRepository
from modules.document_processor import DocumentProcessor
from modules.rag_pipeline import RAGPipeline
from modules.vector_store import FAISSVectorStore
from services.llm_service import LLMService
from tests.sample_dataset import (
    PAPER_A_PAGES,
    PAPER_B_PAGES,
    create_academic_pdf,
    create_scanned_image_pdf,
)


class DeterministicHashEmbeddingManager:
    """Fast, offline bag-of-words hashed embedding manager (dim=256) for unit/integration tests."""

    def __init__(self, dim: int = 256) -> None:
        self.model_name = "test-hash-bow-256"
        self._dim = dim

    @property
    def dimension(self) -> int:
        return self._dim

    def _encode_one(self, text: str) -> np.ndarray:
        vec = np.zeros(self._dim, dtype=np.float32)
        tokens = re.findall(r"[a-z0-9]+", (text or "").lower())
        for tok in tokens:
            h = int(hashlib.md5(tok.encode("utf-8")).hexdigest(), 16)
            vec[h % self._dim] += 1.0
        norm = float(np.linalg.norm(vec))
        if norm > 0:
            vec /= norm
        return vec

    def embed_texts(self, texts: Sequence[str]) -> np.ndarray:
        if not texts:
            return np.zeros((0, self._dim), dtype=np.float32)
        return np.vstack([self._encode_one(t) for t in texts]).astype(np.float32)

    def embed_query(self, query: str) -> np.ndarray:
        return self.embed_texts([query])


@pytest.fixture
def temp_settings(tmp_path: Path) -> AppSettings:
    db_file = (tmp_path / "test_researchmind.db").as_posix()
    settings = AppSettings(
        base_dir=tmp_path,
        data_dir=tmp_path / "data",
        uploads_dir=tmp_path / "data" / "uploads",
        processed_dir=tmp_path / "data" / "processed",
        vector_db_dir=tmp_path / "data" / "vector_db",
        exports_dir=tmp_path / "data" / "exports",
        database_url=f"sqlite:///{db_file}",
        chunk_size=500,
        chunk_overlap=100,
        rag_top_k=4,
        rag_min_similarity=0.05,
    )
    settings.ensure_directories()
    return settings


@pytest.fixture
def repository(temp_settings: AppSettings) -> ResearchRepository:
    return ResearchRepository(database_url=temp_settings.database_url)


@pytest.fixture
def mock_llm_service(temp_settings: AppSettings) -> LLMService:
    """Deterministic mock LLM returning valid structured JSON or cited RAG answers."""

    def _handler(prompt: str, model_name: str) -> str:
        if "Return ONLY valid JSON" in prompt and '"executive_overview"' in prompt:
            return json.dumps(
                {
                    "executive_overview": "SparseGraphFormer combines sliding-window and sparse graph attention for long papers.",
                    "research_problem": "Dense Transformer attention scales quadratically on long documents.",
                    "research_objectives": "Reduce memory while preserving summarization quality on scientific papers.",
                    "main_contributions": [
                        "Introduces Sparse Graph Attention (SGA) using section hub nodes.",
                        "Cuts GPU memory usage by 42% on PubMed and arXiv.",
                    ],
                    "research_methodology": "Hybrid local sliding-window plus section-level sparse graph attention trained with AdamW and LoRA.",
                    "algorithms_and_models": ["SparseGraphFormer", "Sparse Graph Attention", "AdamW", "LoRA"],
                    "dataset_information": "PubMed (133k articles) and arXiv (215k papers).",
                    "experimental_setup": "Batch size 32, 12 epochs, 4 NVIDIA A100 GPUs.",
                    "evaluation_metrics": ["ROUGE-1", "ROUGE-L", "F1-score", "Latency"],
                    "important_results": "48.6 ROUGE-1 and 44.1 ROUGE-L on PubMed; latency reduced from 410 ms to 238 ms.",
                    "limitations": [
                        "Relies on accurate section heading segmentation.",
                        "Higher graph construction cost on noisy OCR text.",
                    ],
                    "future_research_directions": [
                        "Extend to multimodal figure-and-table reasoning.",
                        "Evaluate cross-domain generalization.",
                    ],
                    "overall_significance": "Enables scalable scientific document understanding on modest GPU budgets.",
                }
            )
        if "Return ONLY valid JSON" in prompt and '"dataset_sizes"' in prompt:
            return json.dumps(
                {
                    "paper_title": "SparseGraphFormer: Efficient Long-Document Transformer with Adaptive Graph Attention",
                    "authors": ["Alice Chen", "Marcus Patel", "Elena Novak"],
                    "publication_year": "2025",
                    "abstract": "Standard Transformer architectures incur quadratic complexity; SparseGraphFormer achieves 48.6 ROUGE-1.",
                    "keywords": ["Transformer", "Graph Attention", "Efficiency"],
                    "research_objectives": ["Model paragraph context and cross-section dependencies efficiently."],
                    "methodology": "Sparse Graph Attention with AdamW and LoRA adapters.",
                    "dataset_names": ["PubMed", "arXiv"],
                    "dataset_sizes": {"PubMed": "133k biomedical articles", "arXiv": "215k scientific papers"},
                    "algorithms": ["AdamW", "LoRA"],
                    "model_architectures": ["SparseGraphFormer", "Transformer"],
                    "evaluation_metrics": ["ROUGE-1", "ROUGE-L", "F1-score", "Latency"],
                    "experimental_results": ["48.6 ROUGE-1 on PubMed", "42% lower GPU memory"],
                    "limitations": ["Relies on accurate section heading segmentation."],
                    "future_work": ["Multimodal figure-and-table reasoning."],
                    "references": ["[1] Vaswani et al. Attention Is All You Need. NeurIPS 2017."],
                }
            )
        if "Return ONLY valid JSON" in prompt and '"methodological_comparison"' in prompt:
            return json.dumps(
                {
                    "similarities": ["Both papers evaluate on biomedical literature derived from PubMed."],
                    "differences": ["SparseGraphFormer focuses on long-document summarization whereas MedRAG-Verify focuses on grounded clinical QA."],
                    "strengths_and_weaknesses": {
                        "SparseGraphFormer": {"strengths": ["42% lower GPU memory"], "weaknesses": ["Sensitive to heading segmentation"]},
                        "MedRAG-Verify": {"strengths": ["63% fewer unsupported claims"], "weaknesses": ["Added verification latency"]},
                    },
                    "methodological_comparison": "SparseGraphFormer modifies Transformer attention; MedRAG-Verify pairs BM25+FAISS retrieval with entailment checking.",
                    "research_insights": ["Combining sparse long-context encoding with retrieval verification could reduce both memory and hallucination."],
                }
            )
        if "Return ONLY valid JSON" in prompt and '"recurring_limitations"' in prompt:
            return json.dumps(
                {
                    "recurring_limitations": ["Both papers report degraded robustness on noisy OCR text."],
                    "methodological_divergences": ["Architecture-level efficiency vs retrieval-level verification."],
                    "underexplored_areas_in_collection": ["Multimodal table/figure reasoning and multilingual clinical corpora."],
                    "suggested_research_directions": ["Design OCR-resilient adaptive chunking and graph construction."],
                    "potential_research_questions": ["How does OCR error rate impact sparse graph hubs versus hybrid BM25+FAISS retrieval?"],
                }
            )
        if "### Document-Grounded Analysis" in prompt:
            return (
                "### Document-Grounded Analysis\n"
                "Based on the retrieved paper excerpts, SparseGraphFormer uses Sparse Graph Attention with section hub nodes [paper_a.pdf, p. 2].\n\n"
                "### General AI Knowledge & Explanation\n"
                "In general machine learning theory, sparse attention reduces quadratic complexity to near-linear scaling."
            )
        if "RETRIEVED CONTEXT:" in prompt:
            # Extract first source tag from context so citation test validates grounding
            src_match = re.search(r"\[Source 1: ([^\]]+)\]", prompt)
            tag = src_match.group(1).split("|")[0].strip() if src_match else "paper.pdf, p. 1"
            return f"According to the uploaded paper [{tag}], SparseGraphFormer achieves 48.6 ROUGE-1 on PubMed using AdamW and batch size 32."
        return "### 1. Main Contribution\nMock summary generated for testing.\n### 2. Key Methodology\nTest methodology."

    return LLMService(settings=temp_settings, mock_handler=_handler)


@pytest.fixture
def sample_pdfs(tmp_path: Path):
    pdf_a = create_academic_pdf(
        tmp_path / "paper_a.pdf",
        PAPER_A_PAGES,
        title="SparseGraphFormer: Efficient Long-Document Transformer with Adaptive Graph Attention",
        author="Alice Chen, Marcus Patel, Elena Novak",
    )
    pdf_b = create_academic_pdf(
        tmp_path / "paper_b.pdf",
        PAPER_B_PAGES,
        title="MedRAG-Verify: Grounded Clinical Question Answering with Dual-Encoder Retrieval",
        author="David Kim, Priya Nair",
    )
    scanned_pdf = create_scanned_image_pdf(
        tmp_path / "scanned_paper.pdf",
        [
            "SCANNED RESEARCH NOTE",
            "Transformer Efficiency Study 2025",
            "Accuracy reached 94 percent on CIFAR",
        ],
    )
    return {"paper_a": pdf_a, "paper_b": pdf_b, "scanned": scanned_pdf}


@pytest.fixture
def ingested_workspace(temp_settings, repository, mock_llm_service, sample_pdfs):
    """Ingests Paper A and Paper B into SQLite and FAISS for downstream RAG/analysis tests."""
    emb = DeterministicHashEmbeddingManager()
    store = FAISSVectorStore(store_dir=temp_settings.vector_db_dir, embedding_manager=emb)
    rag = RAGPipeline(
        repository=repository,
        vector_store=store,
        llm_service=mock_llm_service,
        settings=temp_settings,
    )
    processor = DocumentProcessor(repository=repository, settings=temp_settings)

    res_a = processor.process_upload(
        file_bytes=sample_pdfs["paper_a"].read_bytes(),
        filename="paper_a.pdf",
        enable_ocr=False,
        index_callback=lambda d: rag.index_document(d, chunk_size=500, chunk_overlap=100),
    )
    res_b = processor.process_upload(
        file_bytes=sample_pdfs["paper_b"].read_bytes(),
        filename="paper_b.pdf",
        enable_ocr=False,
        index_callback=lambda d: rag.index_document(d, chunk_size=500, chunk_overlap=100),
    )
    assert res_a.document is not None and res_b.document is not None
    return {
        "settings": temp_settings,
        "repo": repository,
        "store": store,
        "rag": rag,
        "llm": mock_llm_service,
        "processor": processor,
        "doc_a": res_a.document,
        "doc_b": res_b.document,
    }
