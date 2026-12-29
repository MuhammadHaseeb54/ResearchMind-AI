"""Tests for page-preserving chunking, embedding caching, and persistent FAISS vector store."""

from __future__ import annotations

from modules.embedding_manager import EmbeddingManager
from modules.text_chunker import TextChunker
from modules.vector_store import FAISSVectorStore
from tests.conftest import DeterministicHashEmbeddingManager


def test_embedding_manager_batching_and_caching():
    em = EmbeddingManager()
    vecs1 = em.embed_texts(["Transformer attention mechanism", "Deep residual learning"])
    vecs2 = em.embed_texts(["Transformer attention mechanism"])
    assert vecs1.shape[0] == 2
    assert vecs1.shape[1] == em.dimension
    assert vecs2.shape == (1, em.dimension)
    assert float((vecs1[0] * vecs2[0]).sum()) > 0.999
    assert em.backend_info != "uninitialized"


def test_chunker_preserves_page_and_section_metadata():
    pages = [
        {"page_number": 1, "section_heading": "1. Introduction", "text": "Sentence A. " * 60},
        {"page_number": 2, "section_heading": "2. Methodology", "text": "Sentence B. " * 60},
    ]
    chunker = TextChunker(chunk_size=300, chunk_overlap=50)
    chunks = chunker.chunk_pages(
        document_id=7,
        filename="demo.pdf",
        paper_title="Demo Paper",
        pages=pages,
    )
    assert len(chunks) >= 4
    assert all(c.document_id == 7 for c in chunks)
    assert all(c.filename == "demo.pdf" for c in chunks)
    p1_chunks = [c for c in chunks if c.page_number == 1]
    p2_chunks = [c for c in chunks if c.page_number == 2]
    assert p1_chunks and all(c.section_heading == "1. Introduction" for c in p1_chunks)
    assert p2_chunks and all(c.section_heading == "2. Methodology" for c in p2_chunks)


def test_faiss_persistence_filtering_and_deletion(ingested_workspace):
    store = ingested_workspace["store"]
    doc_a = ingested_workspace["doc_a"]
    doc_b = ingested_workspace["doc_b"]
    settings = ingested_workspace["settings"]

    stats = store.stats()
    assert stats["total_chunks"] >= 4
    assert stats["indexed_documents"] == 2
    assert stats["index_file_exists"] is True

    # Reload from disk into a fresh FAISSVectorStore instance (simulates Streamlit restart)
    reloaded = FAISSVectorStore(
        store_dir=settings.vector_db_dir,
        embedding_manager=DeterministicHashEmbeddingManager(),
    )
    assert reloaded.stats()["total_chunks"] == stats["total_chunks"]

    # Document-filtered retrieval returns ONLY chunks from the requested paper
    hits_a = reloaded.search("SparseGraphFormer ROUGE PubMed", top_k=3, document_ids=[doc_a.id])
    assert hits_a
    assert all(h.chunk.document_id == doc_a.id for h in hits_a)

    hits_b = reloaded.search("MedRAG-Verify BioASQ Accuracy", top_k=3, document_ids=[doc_b.id])
    assert hits_b
    assert all(h.chunk.document_id == doc_b.id for h in hits_b)

    # Delete document B -> only document A remains
    removed = reloaded.delete_document(doc_b.id)
    assert removed > 0
    assert reloaded.stats()["indexed_documents"] == 1
    assert reloaded.search("MedRAG-Verify", top_k=3, document_ids=[doc_b.id]) == []
