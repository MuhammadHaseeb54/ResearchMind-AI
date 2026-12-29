"""Real (non-mock) integration tests for neural embeddings, two-column PDF extraction,
mid-page section chunking, hybrid FAISS retrieval, and post-generation citation verification."""

from __future__ import annotations

from pathlib import Path

from modules.embedding_manager import EmbeddingManager
from modules.pdf_extractor import PDFExtractor
from modules.rag_pipeline import RAGPipeline
from modules.text_chunker import TextChunker
from modules.vector_store import FAISSVectorStore
from services.llm_service import LLMService
from services.schema_models import Citation
from tests.sample_dataset import PAPER_A_PAGES, create_academic_pdf


def test_real_neural_embeddings_semantic_paraphrase_similarity():
    em = EmbeddingManager()
    vecs = em.embed_texts(
        [
            "GPU memory footprint and inference speed",
            "reduces GPU memory usage by 42% and drops latency from 410 ms to 238 ms",
            "recipe for baking chocolate cake with eggs and butter",
        ]
    )
    assert em.is_neural is True, f"Expected neural embedding backend, got: {em.backend_info}"
    sim_paraphrase = float(vecs[0] @ vecs[1])
    sim_unrelated = float(vecs[0] @ vecs[2])
    assert sim_paraphrase > sim_unrelated + 0.25


def test_real_mid_page_section_chunking_and_faiss_semantic_retrieval(tmp_path: Path, repository, temp_settings):
    pdf_path = create_academic_pdf(
        tmp_path / "paper_real.pdf",
        PAPER_A_PAGES,
        title="SparseGraphFormer: Efficient Long-Document Transformer",
        author="Alice Chen",
    )
    ext = PDFExtractor().extract(pdf_path)
    assert ext.page_count == 3

    chunker = TextChunker(chunk_size=500, chunk_overlap=80)
    chunks = chunker.chunk_pages(
        document_id=101,
        filename="paper_real.pdf",
        paper_title="SparseGraphFormer",
        pages=ext.pages,
    )
    # Page 2 has both "2. Methodology" and "3. Experimental Setup and Datasets"
    p2_sections = {c.section_heading for c in chunks if c.page_number == 2}
    assert any("Methodology" in s for s in p2_sections)
    assert any("Experimental Setup" in s for s in p2_sections)

    em = EmbeddingManager()
    store = FAISSVectorStore(store_dir=temp_settings.vector_db_dir, embedding_manager=em)
    store.add_chunks(chunks)

    # Pure semantic paraphrase query -> must retrieve page 1 or 3 (memory & latency)
    hits = store.search(
        "How much hardware memory is saved and how fast is inference?",
        top_k=2,
        document_ids=[101],
        min_similarity=0.15,
    )
    assert hits
    assert any(h.chunk.page_number in (1, 3) for h in hits)


def test_post_generation_citation_verifier_strips_hallucinated_pages():
    valid_citations = [
        Citation(
            document_id=1,
            filename="paper_a.pdf",
            paper_title="SparseGraphFormer",
            page_number=2,
            section_heading="2. Methodology",
            excerpt="Trained with AdamW.",
            score=0.82,
        )
    ]
    raw = "Trained with AdamW [paper_a.pdf, p. 2] and evaluated on Mars [paper_a.pdf, p. 47]."
    cleaned, unverified = RAGPipeline.verify_inline_citations(raw, valid_citations)
    assert "[paper_a.pdf, p. 2]" in cleaned
    assert "[paper_a.pdf, p. 47]" not in cleaned
    assert "[unverified citation removed]" in cleaned
    assert unverified == ["[paper_a.pdf, p. 47]"]
