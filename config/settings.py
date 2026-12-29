"""Centralized configuration and model registries for ResearchMind AI."""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Dict, List

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


@dataclass(frozen=True)
class ModelSpec:
    """Metadata describing a supported HuggingFace LLM."""

    display_name: str
    repo_id: str
    is_chat: bool
    description: str
    is_legacy_original: bool = False
    max_context_chars: int = 12000


# Preserves all 3 original models + adds modern active HuggingFace Inference models
MODEL_REGISTRY: Dict[str, ModelSpec] = {
    "Zephyr-7B": ModelSpec(
        display_name="Zephyr-7B",
        repo_id="HuggingFaceH4/zephyr-7b-beta",
        is_chat=True,
        description="Original project model — instruction-tuned 7B chat model.",
        is_legacy_original=True,
        max_context_chars=12000,
    ),
    "Flan-T5": ModelSpec(
        display_name="Flan-T5",
        repo_id="google/flan-t5-large",
        is_chat=False,
        description="Original project model — Google Flan-T5 Large seq2seq model.",
        is_legacy_original=True,
        max_context_chars=3500,
    ),
    "Mistral-7B": ModelSpec(
        display_name="Mistral-7B",
        repo_id="mistralai/Mistral-7B-Instruct-v0.1",
        is_chat=True,
        description="Original project model — Mistral 7B Instruct v0.1.",
        is_legacy_original=True,
        max_context_chars=12000,
    ),
    "Qwen2.5-7B-Instruct": ModelSpec(
        display_name="Qwen2.5-7B-Instruct",
        repo_id="Qwen/Qwen2.5-7B-Instruct",
        is_chat=True,
        description="High-accuracy open model for long academic context and JSON outputs.",
        is_legacy_original=False,
        max_context_chars=24000,
    ),
    "Llama-3.1-8B-Instruct": ModelSpec(
        display_name="Llama-3.1-8B-Instruct",
        repo_id="meta-llama/Llama-3.1-8B-Instruct",
        is_chat=True,
        description="Strong general reasoning and structured research synthesis.",
        is_legacy_original=False,
        max_context_chars=24000,
    ),
    "Mistral-7B-v0.3": ModelSpec(
        display_name="Mistral-7B-v0.3",
        repo_id="mistralai/Mistral-7B-Instruct-v0.3",
        is_chat=True,
        description="Updated Mistral 7B Instruct v0.3 with broader Inference API availability.",
        is_legacy_original=False,
        max_context_chars=16000,
    ),
}

EMBEDDING_MODELS: Dict[str, str] = {
    "all-MiniLM-L6-v2 (Fast, 384d)": "sentence-transformers/all-MiniLM-L6-v2",
    "all-mpnet-base-v2 (Higher accuracy, 768d)": "sentence-transformers/all-mpnet-base-v2",
    "bge-small-en-v1.5 (Academic retrieval, 384d)": "BAAI/bge-small-en-v1.5",
    "potion-base-8M (Ultra-fast neural Model2Vec, 256d)": "minishlab/potion-base-8M",
}

# Preserved from original paper_sumerizer.py
PREDEFINED_PAPERS: List[str] = [
    "Attention Is All You Need",
    "BERT: Pre-training of Deep Bidirectional Transformers",
    "GPT-3: Language Models are Few-Shot Learners",
    "ResNet: Deep Residual Learning for Image Recognition",
    "YOLO: Real-Time Object Detection",
    "Diffusion Models Beat GANs on Image Synthesis",
    "AlexNet: ImageNet Classification with Deep CNNs",
    "Custom Paper (Enter Below)",
]

SUMMARY_STYLES: List[str] = [
    "Quick Summary",
    "Detailed Summary",
    "Technical Summary",
    "Beginner-Friendly Summary",
    "Executive Summary",
    "Section-Wise Summary",
]

LEGACY_SUMMARY_STYLES: List[str] = [
    "Simple",
    "Technical",
    "Beginner-friendly",
]


@dataclass
class AppSettings:
    """Application runtime settings loaded from environment variables."""

    app_name: str = "ResearchMind AI"
    app_tagline: str = "AI-Powered Research Paper Analysis & Intelligence Platform"
    base_dir: Path = BASE_DIR
    data_dir: Path = BASE_DIR / "data"
    uploads_dir: Path = BASE_DIR / "data" / "uploads"
    processed_dir: Path = BASE_DIR / "data" / "processed"
    vector_db_dir: Path = BASE_DIR / "data" / "vector_db"
    exports_dir: Path = BASE_DIR / "data" / "exports"

    huggingface_api_token: str = ""
    default_llm_model: str = "Zephyr-7B"
    llm_temperature: float = 0.3
    llm_max_new_tokens: int = 1024
    llm_timeout_seconds: int = 60
    llm_max_retries: int = 2

    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    chunk_size: int = 1000
    chunk_overlap: int = 200
    rag_top_k: int = 5
    rag_min_similarity: float = 0.18

    max_file_size_mb: int = 25
    ocr_min_chars_per_page: int = 40

    database_url: str = ""
    log_level: str = "INFO"

    def ensure_directories(self) -> None:
        """Create required runtime storage directories safely."""
        for directory in (
            self.data_dir,
            self.uploads_dir,
            self.processed_dir,
            self.vector_db_dir,
            self.exports_dir,
        ):
            directory.mkdir(parents=True, exist_ok=True)


def _env_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def _env_float(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        return float(raw)
    except ValueError:
        return default


@lru_cache(maxsize=1)
def get_settings() -> AppSettings:
    """Return cached application settings populated from environment."""
    is_vercel = bool(os.getenv("VERCEL") or os.getenv("VERCEL_ENV"))
    custom_data_dir = os.getenv("DATA_DIR", "").strip()
    if custom_data_dir:
        resolved_data_dir = Path(custom_data_dir)
    elif is_vercel:
        resolved_data_dir = Path("/tmp/researchmind_data")
    else:
        resolved_data_dir = BASE_DIR / "data"

    if is_vercel:
        hf_cache = str(resolved_data_dir / "hf_cache")
        os.environ.setdefault("HF_HOME", hf_cache)
        os.environ.setdefault("HUGGINGFACE_HUB_CACHE", hf_cache)

    default_db_path = (resolved_data_dir / "researchmind.db").as_posix()
    settings = AppSettings(
        data_dir=resolved_data_dir,
        uploads_dir=resolved_data_dir / "uploads",
        processed_dir=resolved_data_dir / "processed",
        vector_db_dir=resolved_data_dir / "vector_db",
        exports_dir=resolved_data_dir / "exports",
        huggingface_api_token=os.getenv("HUGGINGFACEHUB_API_TOKEN", "").strip(),
        default_llm_model=os.getenv("DEFAULT_LLM_MODEL", "Zephyr-7B").strip(),
        llm_temperature=_env_float("LLM_TEMPERATURE", 0.3),
        llm_max_new_tokens=_env_int("LLM_MAX_NEW_TOKENS", 1024),
        llm_timeout_seconds=_env_int("LLM_TIMEOUT_SECONDS", 60),
        llm_max_retries=_env_int("LLM_MAX_RETRIES", 2),
        embedding_model=os.getenv(
            "EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2"
        ).strip(),
        chunk_size=_env_int("CHUNK_SIZE", 1000),
        chunk_overlap=_env_int("CHUNK_OVERLAP", 200),
        rag_top_k=_env_int("RAG_TOP_K", 5),
        rag_min_similarity=_env_float("RAG_MIN_SIMILARITY", 0.18),
        max_file_size_mb=_env_int("MAX_FILE_SIZE_MB", 25),
        ocr_min_chars_per_page=_env_int("OCR_MIN_CHARS_PER_PAGE", 40),
        database_url=os.getenv(
            "DATABASE_URL", f"sqlite:///{default_db_path}"
        ).strip(),
        log_level=os.getenv("LOG_LEVEL", "INFO").strip().upper(),
    )
    settings.ensure_directories()
    return settings
