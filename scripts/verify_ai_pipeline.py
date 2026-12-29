"""Real, zero-mock end-to-end verification and benchmark of all 7 core AI stages.

Run directly from PowerShell:
    python scripts/verify_ai_pipeline.py
"""

from __future__ import annotations

import sys
import tempfile
import time
from pathlib import Path

# Ensure project root is on sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from config.settings import AppSettings
from database.db import get_engine
from database.repository import ResearchRepository
from modules.document_processor import DocumentProcessor
from modules.embedding_manager import EmbeddingManager
from modules.pdf_extractor import PDFExtractor
from modules.rag_pipeline import RAGPipeline
from modules.summarizer import PaperSummarizer
from modules.text_chunker import TextChunker
from modules.vector_store import FAISSVectorStore
from services.llm_service import LLMService
from tests.sample_dataset import (
    EVAL_QA_DATASET,
    PAPER_A_PAGES,
    PAPER_B_PAGES,
    create_academic_pdf,
    create_scanned_image_pdf,
)


def main() -> int:
    print("=" * 76)
    print("ResearchMind AI — REAL (Zero-Mock) 7-Stage AI Pipeline Verification")
    print("=" * 76)

    with tempfile.TemporaryDirectory(prefix="researchmind_verify_") as tmp:
        tmp_path = Path(tmp)
        settings = AppSettings(
            base_dir=tmp_path,
            data_dir=tmp_path / "data",
            uploads_dir=tmp_path / "data" / "uploads",
            processed_dir=tmp_path / "data" / "processed",
            vector_db_dir=tmp_path / "data" / "vector_db",
            exports_dir=tmp_path / "data" / "exports",
            database_url=f"sqlite:///{(tmp_path / 'verify.db').as_posix()}",
            chunk_size=550,
            chunk_overlap=100,
            rag_top_k=3,
            rag_min_similarity=0.15,
        )
        settings.ensure_directories()

        # Generate real academic PDFs + scanned OCR PDF
        pdf_a = create_academic_pdf(
            tmp_path / "sparsegraphformer_2025.pdf",
            PAPER_A_PAGES,
            title="SparseGraphFormer: Efficient Long-Document Transformer with Adaptive Graph Attention",
            author="Alice Chen, Marcus Patel, Elena Novak",
        )
        pdf_b = create_academic_pdf(
            tmp_path / "medrag_verify_2024.pdf",
            PAPER_B_PAGES,
            title="MedRAG-Verify: Grounded Clinical Question Answering with Dual-Encoder Retrieval",
            author="David Kim, Priya Nair",
        )
        pdf_scan = create_scanned_image_pdf(
            tmp_path / "scanned_note.pdf",
            ["SCANNED RESEARCH NOTE", "Transformer Efficiency Study 2025", "Accuracy reached 94 percent"],
        )

        # ------------------------------------------------------------------
        # STAGE 1: PDF Extraction & OCR
        # ------------------------------------------------------------------
        t0 = time.perf_counter()
        repo = ResearchRepository(database_url=settings.database_url)
        processor = DocumentProcessor(repository=repo, settings=settings)

        res_a = processor.process_upload(
            file_bytes=pdf_a.read_bytes(), filename=pdf_a.name, enable_ocr=True
        )
        res_b = processor.process_upload(
            file_bytes=pdf_b.read_bytes(), filename=pdf_b.name, enable_ocr=True
        )
        res_scan = processor.process_upload(
            file_bytes=pdf_scan.read_bytes(), filename=pdf_scan.name, enable_ocr=True
        )
        assert res_a.document and res_b.document and res_scan.document
        print(
            f"[1/7] PDF Extraction + OCR PASSED in {time.perf_counter() - t0:.2f}s | "
            f"Paper A: {res_a.document.page_count}p ({res_a.document.word_count} words), "
            f"Paper B: {res_b.document.page_count}p, "
            f"Scanned OCR backend='{processor.ocr_processor.backend_name}' ({res_scan.ocr_pages_processed} OCR page)"
        )

        # ------------------------------------------------------------------
        # STAGE 2: Page-Aware & Section-Aware Document Chunking
        # ------------------------------------------------------------------
        t0 = time.perf_counter()
        chunker = TextChunker(chunk_size=settings.chunk_size, chunk_overlap=settings.chunk_overlap)
        pages_a = repo.get_document_pages(res_a.document.id)
        chunks_a = chunker.chunk_pages(
            document_id=res_a.document.id,
            filename=res_a.document.filename,
            paper_title=res_a.document.title,
            pages=pages_a,
        )
        unique_sections = sorted({c.section_heading for c in chunks_a})
        unique_pages = sorted({c.page_number for c in chunks_a})
        assert unique_pages == [1, 2, 3], f"Expected pages [1,2,3], got {unique_pages}"
        assert len(unique_sections) >= 3, f"Expected >=3 tracked sections, got {unique_sections}"
        print(
            f"[2/7] Document Chunking PASSED in {time.perf_counter() - t0:.3f}s | "
            f"{len(chunks_a)} chunks | Pages preserved: {unique_pages} | Sections: {unique_sections}"
        )

        # ------------------------------------------------------------------
        # STAGE 3: Real Neural Embedding Generation
        # ------------------------------------------------------------------
        t0 = time.perf_counter()
        emb = EmbeddingManager()
        probe_vecs = emb.embed_texts(
            [
                "GPU memory footprint and inference speed",
                "reduces GPU memory usage by 42% and lowers latency from 410 ms to 238 ms",
                "chocolate lava cake baking recipe with sugar and butter",
            ]
        )
        sim_related = float(probe_vecs[0] @ probe_vecs[1])
        sim_unrelated = float(probe_vecs[0] @ probe_vecs[2])
        assert emb.is_neural, f"Expected real neural embeddings, got {emb.backend_info}"
        assert sim_related > sim_unrelated + 0.25, (
            f"Weak semantic separation: related={sim_related:.3f}, unrelated={sim_unrelated:.3f}"
        )
        print(
            f"[3/7] Neural Embeddings PASSED in {time.perf_counter() - t0:.2f}s | "
            f"Backend: {emb.backend_info} (dim={emb.dimension}) | "
            f"sim(paraphrase)={sim_related:.3f} vs sim(unrelated)={sim_unrelated:.3f}"
        )

        # ------------------------------------------------------------------
        # STAGE 4: Persistent FAISS Vector Storage
        # ------------------------------------------------------------------
        t0 = time.perf_counter()
        store = FAISSVectorStore(store_dir=settings.vector_db_dir, embedding_manager=emb)
        llm = LLMService(settings=settings)
        rag = RAGPipeline(repository=repo, vector_store=store, llm_service=llm, settings=settings)

        n_a = rag.index_document(res_a.document, chunk_size=550, chunk_overlap=100)
        n_b = rag.index_document(res_b.document, chunk_size=550, chunk_overlap=100)

        # Reload FAISS from disk into a fresh instance to verify true persistence
        reloaded_store = FAISSVectorStore(store_dir=settings.vector_db_dir, embedding_manager=emb)
        assert reloaded_store.stats()["total_chunks"] == n_a + n_b
        rag_reloaded = RAGPipeline(
            repository=repo, vector_store=reloaded_store, llm_service=llm, settings=settings
        )
        print(
            f"[4/7] Persistent FAISS Storage PASSED in {time.perf_counter() - t0:.2f}s | "
            f"Indexed {n_a + n_b} chunks across 2 papers | Reloaded cleanly from disk"
        )

        # ------------------------------------------------------------------
        # STAGE 5 & 6: RAG QA + Accurate Page-Level Citations (Zero Mocks)
        # ------------------------------------------------------------------
        t0 = time.perf_counter()
        doc_map = {"paper_a": res_a.document, "paper_b": res_b.document}
        page_hits = 0
        keyword_hits = 0

        # Include a pure semantic paraphrase query (no exact metric words)
        eval_cases = list(EVAL_QA_DATASET) + [
            {
                "paper": "paper_a",
                "question": "How fast does the proposed method run and how much hardware memory does it save?",
                "expected_pages": [1, 3],
                "expected_keywords": ["42%", "238"],
            }
        ]

        for case in eval_cases:
            doc = doc_map[case["paper"]]
            ans = rag_reloaded.answer_question(
                case["question"],
                document_ids=[doc.id],
                top_k=3,
                min_similarity=0.15,
            )
            retrieved_pages = [c.page_number for c in ans.citations]
            if any(ep in retrieved_pages for ep in case["expected_pages"]):
                page_hits += 1
            evidence_blob = (ans.answer + " " + " ".join(c.excerpt for c in ans.citations)).lower()
            if any(kw in evidence_blob for kw in case["expected_keywords"]):
                keyword_hits += 1
            assert all(c.document_id == doc.id for c in ans.citations), "Cross-document citation leak!"

        # Test unanswerable query refusal
        refusal = rag_reloaded.answer_question(
            "What is the best recipe for baking sourdough bread with rosemary?",
            document_ids=[res_a.document.id],
            top_k=3,
            min_similarity=0.35,
        )
        assert refusal.sufficient_context is False and refusal.citations == [], (
            f"Unanswerable query should have 0 citations, got {refusal.citations}"
        )

        # Test post-generation citation verifier strips fabricated page numbers
        cleaned, unverified = RAGPipeline.verify_inline_citations(
            "Result is 48.6 [sparsegraphformer_2025.pdf, p. 3] and fake claim [sparsegraphformer_2025.pdf, p. 99].",
            rag_reloaded._build_citations(reloaded_store.search("48.6 ROUGE", top_k=2, document_ids=[res_a.document.id])),
        )
        assert "[unverified citation removed]" in cleaned and len(unverified) == 1

        page_recall = page_hits / len(eval_cases)
        kw_recall = keyword_hits / len(eval_cases)
        assert page_recall == 1.0, f"Expected 100% page recall, got {page_recall:.0%}"
        print(
            f"[5/7 & 6/7] RAG QA + Page Citations PASSED in {time.perf_counter() - t0:.2f}s | "
            f"Page Recall@3: {page_hits}/{len(eval_cases)} ({page_recall:.0%}) | "
            f"Evidence Match: {keyword_hits}/{len(eval_cases)} ({kw_recall:.0%}) | "
            f"Unanswerable Refusal: PASS | Fabricated Citation Stripper: PASS | "
            f"Live HF LLM Token Configured: {llm.has_api_token}"
        )

        # ------------------------------------------------------------------
        # STAGE 7: Hierarchical Structured Summarization (Zero Mocks)
        # ------------------------------------------------------------------
        t0 = time.perf_counter()
        summarizer = PaperSummarizer(repository=repo, llm_service=llm)
        summary_obj, summary_md = summarizer.summarize_document(
            res_a.document,
            summary_type="Section-Wise Summary",
            model_name=settings.default_llm_model,
            save_to_db=True,
        )
        assert summary_obj.paper_title == res_a.document.title
        assert summary_obj.supporting_pages == [1, 2, 3]
        assert len(summary_obj.section_summaries) >= 2
        assert "48.6" in summary_obj.important_results or "48.6" in summary_obj.executive_overview
        assert "ROUGE-1" in summary_obj.evaluation_metrics
        assert summary_obj.limitations
        assert "## 1. Research Problem" in summary_md and "## 12. Overall Significance" in summary_md
        print(
            f"[7/7] Structured Summarization PASSED in {time.perf_counter() - t0:.2f}s | "
            f"Sections summarized: {len(summary_obj.section_summaries)} | "
            f"Metrics detected: {summary_obj.evaluation_metrics} | "
            f"Used remote HF LLM: {not summary_obj.used_fallback}"
        )
        get_engine(settings.database_url).dispose()

    print("=" * 76)
    print("ALL 7 CORE AI PIPELINE STAGES VERIFIED SUCCESSFULLY (ZERO MOCKS)")
    if not llm.has_api_token:
        print(
            "NOTE: HUGGINGFACEHUB_API_TOKEN is not set in .env, so generative LLM synthesis "
            "honestly ran in local extractive mode. Add HUGGINGFACEHUB_API_TOKEN to .env "
            "and re-run this script to verify live remote HuggingFace LLM generation as well."
        )
    print("=" * 76)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
