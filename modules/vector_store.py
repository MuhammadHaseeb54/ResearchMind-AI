"""Persistent FAISS vector store with metadata sidecar, document filtering, and safe rebuilds."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Set

import faiss
import numpy as np

from config.logging_config import get_logger
from config.settings import get_settings
from modules.embedding_manager import EmbeddingManager
from modules.text_chunker import DocumentChunk

logger = get_logger("vector_store")


@dataclass
class RetrievedChunk:
    """Chunk paired with its cosine similarity score."""

    chunk: DocumentChunk
    score: float


class FAISSVectorStore:
    """Persistent cosine-similarity FAISS index separated from relational SQLite metadata."""

    def __init__(
        self,
        *,
        store_dir: Optional[Path] = None,
        embedding_manager: Optional[EmbeddingManager] = None,
    ) -> None:
        self.store_dir = Path(store_dir or get_settings().vector_db_dir)
        self.store_dir.mkdir(parents=True, exist_ok=True)
        self.index_path = self.store_dir / "researchmind.faiss"
        self.meta_path = self.store_dir / "chunks_metadata.json"

        self.embedding_manager = embedding_manager or EmbeddingManager()
        self._index: Optional[faiss.Index] = None
        self._chunks: List[DocumentChunk] = []
        self._index_dim: Optional[int] = None
        self._stored_embedding_model: str = self.embedding_manager.model_name

        self._load()

    def _load(self) -> None:
        """Load persisted FAISS index and chunk metadata from disk if present."""
        if not self.index_path.exists() or not self.meta_path.exists():
            self._index = None
            self._chunks = []
            self._index_dim = None
            return

        try:
            payload = json.loads(self.meta_path.read_text(encoding="utf-8"))
            self._chunks = [DocumentChunk.from_dict(item) for item in payload.get("chunks", [])]
            self._stored_embedding_model = payload.get(
                "embedding_model", self.embedding_manager.model_name
            )
            self._index = faiss.read_index(str(self.index_path))
            self._index_dim = int(self._index.d)

            if self._index.ntotal != len(self._chunks):
                logger.warning(
                    "FAISS count (%d) != metadata count (%d); rebuilding index.",
                    self._index.ntotal,
                    len(self._chunks),
                )
                self._rebuild_from_chunks()
        except Exception as exc:
            logger.error("Failed to load persisted FAISS store (%s); starting clean.", exc)
            self._index = None
            self._chunks = []
            self._index_dim = None

    def _save(self) -> None:
        """Persist FAISS index and metadata sidecar atomically."""
        payload = {
            "embedding_model": self._stored_embedding_model,
            "dimension": self._index_dim,
            "total_chunks": len(self._chunks),
            "chunks": [c.to_dict() for c in self._chunks],
        }
        tmp_meta = self.meta_path.with_suffix(".tmp")
        tmp_meta.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        tmp_meta.replace(self.meta_path)

        if self._index is not None:
            faiss.write_index(self._index, str(self.index_path))
        elif self.index_path.exists():
            try:
                self.index_path.unlink()
            except OSError:
                pass

    def _rebuild_from_chunks(self) -> None:
        """Re-embed all retained chunks into a fresh IndexFlatIP."""
        if not self._chunks:
            self._index = None
            self._index_dim = None
            self._save()
            return

        vectors = self.embedding_manager.embed_texts([c.text for c in self._chunks])
        dim = int(vectors.shape[1])
        index = faiss.IndexFlatIP(dim)
        index.add(vectors)
        self._index = index
        self._index_dim = dim
        self._stored_embedding_model = self.embedding_manager.model_name
        self._save()

    def add_chunks(self, chunks: Sequence[DocumentChunk]) -> int:
        """Add chunks to the vector store (replacing any prior chunks for the same document IDs)."""
        if not chunks:
            return 0

        doc_ids_to_replace = {c.document_id for c in chunks}
        existing_has_overlap = any(c.document_id in doc_ids_to_replace for c in self._chunks)

        if existing_has_overlap:
            self._chunks = [c for c in self._chunks if c.document_id not in doc_ids_to_replace]
            self._chunks.extend(chunks)
            self._rebuild_from_chunks()
            return len(chunks)

        vectors = self.embedding_manager.embed_texts([c.text for c in chunks])
        dim = int(vectors.shape[1])

        # Handle embedding model dimension change cleanly
        if self._index is not None and self._index_dim != dim:
            logger.warning(
                "Embedding dimension changed (%s -> %d); rebuilding FAISS index.",
                self._index_dim,
                dim,
            )
            self._chunks.extend(chunks)
            self._rebuild_from_chunks()
            return len(chunks)

        if self._index is None:
            self._index = faiss.IndexFlatIP(dim)
            self._index_dim = dim
            self._stored_embedding_model = self.embedding_manager.model_name

        self._index.add(vectors)
        self._chunks.extend(chunks)
        self._save()
        return len(chunks)

    def delete_document(self, document_id: int) -> int:
        """Remove all chunks belonging to a document and rebuild the FAISS index."""
        before = len(self._chunks)
        self._chunks = [c for c in self._chunks if c.document_id != document_id]
        removed = before - len(self._chunks)
        if removed > 0:
            self._rebuild_from_chunks()
        return removed

    @staticmethod
    def _tokenize_academic(text: str) -> Set[str]:
        """Extract informative lowercase tokens (keeping technical identifiers, numbers, and acronyms)."""
        stopwords = {
            "the", "and", "for", "with", "that", "this", "from", "are", "was", "were",
            "what", "which", "how", "why", "does", "did", "can", "into", "about", "paper",
            "have", "has", "had", "not", "but", "they", "their", "its", "our", "used",
        }
        return {
            tok
            for tok in re.findall(r"[a-z0-9][a-z0-9\-\._]*", (text or "").lower())
            if len(tok) >= 2 and tok not in stopwords
        }

    def search(
        self,
        query: str,
        *,
        top_k: int = 5,
        document_ids: Optional[Sequence[int]] = None,
        min_similarity: float = 0.0,
        lexical_weight: float = 0.15,
    ) -> List[RetrievedChunk]:
        """Retrieve top-k chunks via FAISS cosine similarity + lightweight academic exact-term reranking."""
        if not query.strip() or self._index is None or not self._chunks:
            return []

        query_vec = self.embedding_manager.embed_query(query)
        if self._index_dim is not None and int(query_vec.shape[1]) != self._index_dim:
            logger.warning("Query embedding dim mismatch; rebuilding index with active embedding model.")
            self._rebuild_from_chunks()
            if self._index is None:
                return []

        allowed_ids = set(document_ids) if document_ids else None
        # Fetch wider candidate pool from FAISS so hybrid reranking can promote exact technical matches
        search_k = (
            len(self._chunks)
            if allowed_ids is not None
            else min(len(self._chunks), max(top_k * 4, 24))
        )
        scores, indices = self._index.search(query_vec, search_k)

        query_tokens = self._tokenize_academic(query)
        candidates: List[RetrievedChunk] = []

        for score, idx in zip(scores[0], indices[0]):
            if idx < 0 or idx >= len(self._chunks):
                continue
            chunk = self._chunks[idx]
            if allowed_ids is not None and chunk.document_id not in allowed_ids:
                continue
            dense_sim = float(score)
            if dense_sim < min_similarity:
                continue

            # Hybrid lexical boost rewards exact paper metrics, dataset names, and technical acronyms
            if query_tokens and lexical_weight > 0:
                chunk_tokens = self._tokenize_academic(f"{chunk.section_heading} {chunk.text}")
                overlap_ratio = len(query_tokens & chunk_tokens) / max(1, len(query_tokens))
                hybrid_score = (1.0 - lexical_weight) * dense_sim + lexical_weight * overlap_ratio
            else:
                hybrid_score = dense_sim

            candidates.append(RetrievedChunk(chunk=chunk, score=hybrid_score))

        candidates.sort(key=lambda item: item.score, reverse=True)
        return candidates[:top_k]

    def get_document_chunks(self, document_id: int) -> List[DocumentChunk]:
        """Return all indexed chunks for a specific document in page order."""
        return [c for c in self._chunks if c.document_id == document_id]

    def stats(self) -> Dict[str, object]:
        doc_counts: Dict[int, int] = {}
        for c in self._chunks:
            doc_counts[c.document_id] = doc_counts.get(c.document_id, 0) + 1
        return {
            "total_chunks": len(self._chunks),
            "indexed_documents": len(doc_counts),
            "dimension": self._index_dim or 0,
            "embedding_model": self._stored_embedding_model,
            "index_file_exists": self.index_path.exists(),
        }
