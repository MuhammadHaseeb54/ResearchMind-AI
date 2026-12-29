"""Semantic embedding manager with SentenceTransformers, HF API, pure-NumPy neural model2vec, and caching."""

from __future__ import annotations

import hashlib
import os
from typing import Dict, List, Optional, Sequence

import numpy as np

from config.logging_config import get_logger
from config.settings import get_settings

logger = get_logger("embedding_manager")

_DEFAULT_MODEL2VEC_REPO = "minishlab/potion-base-8M"


class EmbeddingManager:
    """Generates L2-normalized semantic neural embeddings with batching and caching.

    Backend resolution order:
      1. Local SentenceTransformer (when PyTorch loads cleanly)
      2. Local Model2Vec static neural embeddings (`minishlab/potion-base-8M`, pure NumPy, zero PyTorch DLLs)
      3. Remote HuggingFace InferenceClient feature_extraction (when HF token is configured)
      4. Offline scikit-learn HashingVectorizer (last-resort fallback)
    """

    def __init__(
        self,
        model_name: Optional[str] = None,
        batch_size: int = 32,
        device: Optional[str] = None,
    ) -> None:
        self.model_name = model_name or get_settings().embedding_model
        self.batch_size = batch_size
        self.device = device

        self._st_model = None
        self._m2v_model = None
        self._hf_client = None
        self._fallback_vectorizer = None

        self._dim: Optional[int] = None
        self._backend: str = "uninitialized"
        self._fallback_reason: str = ""
        self._cache: Dict[str, np.ndarray] = {}
        self._max_cache_entries = 5000

    def _ensure_initialized(self) -> None:
        if self._backend != "uninitialized":
            return

        # Tier 1: Local SentenceTransformer (PyTorch)
        try:
            logger.info("Loading SentenceTransformer embedding model: %s", self.model_name)
            import torch  # noqa: F401  # Fast-fail if Windows VC++ DLL is missing
            from sentence_transformers import SentenceTransformer

            kwargs = {}
            if self.device:
                kwargs["device"] = self.device
            self._st_model = SentenceTransformer(self.model_name, **kwargs)
            self._dim = int(self._st_model.get_sentence_embedding_dimension())
            self._backend = f"sentence-transformers ({self.model_name})"
            logger.info("Loaded SentenceTransformer '%s' (dim=%d)", self.model_name, self._dim)
            return
        except Exception as st_exc:
            self._fallback_reason = str(st_exc)
            logger.warning(
                "Local SentenceTransformer unavailable (%s); trying pure-NumPy neural model2vec.",
                st_exc,
            )

        # Tier 2: Local pure-NumPy neural embeddings via Model2Vec (real neural embeddings, zero PyTorch DLLs)
        try:
            from model2vec import StaticModel

            repo = self.model_name if "potion" in self.model_name.lower() or "m2v" in self.model_name.lower() else _DEFAULT_MODEL2VEC_REPO
            self._m2v_model = StaticModel.from_pretrained(repo)
            probe = self._m2v_model.encode(["probe"])
            self._dim = int(np.asarray(probe).shape[-1])
            self._backend = f"model2vec-neural ({repo})"
            logger.info("Loaded pure-NumPy neural Model2Vec '%s' (dim=%d)", repo, self._dim)
            return
        except Exception as m2v_exc:
            logger.warning("Model2Vec unavailable (%s); checking HF feature_extraction API.", m2v_exc)

        # Tier 3: Remote HuggingFace feature_extraction API
        token = (os.getenv("HUGGINGFACEHUB_API_TOKEN") or get_settings().huggingface_api_token).strip()
        if token and token != "your_huggingface_token_here":
            try:
                from huggingface_hub import InferenceClient

                client = InferenceClient(token=token, timeout=30)
                probe = np.asarray(
                    client.feature_extraction("probe", model=self.model_name), dtype=np.float32
                )
                if probe.ndim == 2:
                    probe = probe.mean(axis=0)
                self._hf_client = client
                self._dim = int(probe.shape[-1])
                self._backend = f"hf-inference-api ({self.model_name})"
                logger.info("Initialized HF feature_extraction embeddings (dim=%d)", self._dim)
                return
            except Exception as hf_exc:
                logger.warning("HF feature_extraction failed (%s); falling back to hashing.", hf_exc)

        # Tier 4: Offline scikit-learn HashingVectorizer fallback
        from sklearn.feature_extraction.text import HashingVectorizer

        self._fallback_vectorizer = HashingVectorizer(
            n_features=384,
            alternate_sign=False,
            norm="l2",
            ngram_range=(1, 2),
            lowercase=True,
            dtype=np.float32,
        )
        self._dim = 384
        self._backend = "sklearn-hashing-fallback (384d)"
        logger.warning("Using offline sklearn HashingVectorizer fallback (384d).")

    @property
    def backend_info(self) -> str:
        if self._backend == "uninitialized":
            return f"lazy ({self.model_name})"
        return self._backend

    @property
    def is_neural(self) -> bool:
        self._ensure_initialized()
        return "hashing" not in self._backend

    @property
    def dimension(self) -> int:
        self._ensure_initialized()
        assert self._dim is not None
        return self._dim

    @staticmethod
    def _text_key(text: str) -> str:
        return hashlib.sha256(text.encode("utf-8")).hexdigest()

    @staticmethod
    def _l2_normalize(vectors: np.ndarray) -> np.ndarray:
        arr = np.asarray(vectors, dtype=np.float32)
        if arr.ndim == 1:
            arr = arr.reshape(1, -1)
        norms = np.linalg.norm(arr, axis=1, keepdims=True)
        norms = np.where(norms == 0, 1.0, norms)
        return (arr / norms).astype(np.float32)

    def _encode_batch(self, texts: List[str]) -> np.ndarray:
        self._ensure_initialized()
        if self._st_model is not None:
            encoded = self._st_model.encode(
                texts,
                batch_size=self.batch_size,
                show_progress_bar=False,
                convert_to_numpy=True,
                normalize_embeddings=True,
            )
            return self._l2_normalize(encoded)

        if self._m2v_model is not None:
            encoded = self._m2v_model.encode(texts)
            return self._l2_normalize(encoded)

        if self._hf_client is not None:
            vecs = []
            for t in texts:
                raw = np.asarray(
                    self._hf_client.feature_extraction(t, model=self.model_name), dtype=np.float32
                )
                if raw.ndim == 2:
                    raw = raw.mean(axis=0)
                vecs.append(raw)
            return self._l2_normalize(np.vstack(vecs))

        assert self._fallback_vectorizer is not None
        encoded = self._fallback_vectorizer.transform(texts).toarray()
        return self._l2_normalize(encoded)

    def embed_texts(self, texts: Sequence[str]) -> np.ndarray:
        """Encode texts into float32 L2-normalized semantic vectors using cache + batching."""
        if not texts:
            return np.zeros((0, self.dimension), dtype=np.float32)

        keys = [self._text_key(t) for t in texts]
        missing_indices: List[int] = []
        missing_texts: List[str] = []

        for idx, (text, key) in enumerate(zip(texts, keys)):
            if key not in self._cache:
                missing_indices.append(idx)
                missing_texts.append(text)

        if missing_texts:
            encoded = self._encode_batch(missing_texts)
            if len(self._cache) + len(missing_texts) > self._max_cache_entries:
                self._cache.clear()
            for idx, vec in zip(missing_indices, encoded):
                self._cache[keys[idx]] = vec

        return np.vstack([self._cache[k] for k in keys]).astype(np.float32)

    def embed_query(self, query: str) -> np.ndarray:
        """Encode a single search query into a 2D (1, dim) L2-normalized float32 vector."""
        return self.embed_texts([query])

    def clear_cache(self) -> None:
        self._cache.clear()
