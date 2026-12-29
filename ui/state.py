"""Centralized Streamlit session state initialization and @st.cache_resource service providers."""

from __future__ import annotations

import streamlit as st

from config.logging_config import setup_logging
from config.settings import get_settings
from database.repository import ResearchRepository
from modules.document_processor import DocumentProcessor
from modules.embedding_manager import EmbeddingManager
from modules.information_extractor import InformationExtractor
from modules.paper_comparator import PaperComparator
from modules.rag_pipeline import RAGPipeline
from modules.report_generator import ReportGenerator
from modules.research_assistant import ResearchAssistant
from modules.research_gap_analyzer import ResearchGapAnalyzer
from modules.summarizer import PaperSummarizer
from modules.vector_store import FAISSVectorStore
from services.llm_service import LLMService


def init_session_state() -> None:
    """Initialize all shared per-user Streamlit session state defaults in one place."""
    settings = get_settings()
    setup_logging(settings.log_level, settings.data_dir / "researchmind.log")

    defaults = {
        "active_model": settings.default_llm_model,
        "llm_temperature": settings.llm_temperature,
        "llm_max_new_tokens": settings.llm_max_new_tokens,
        "embedding_model": settings.embedding_model,
        "chunk_size": settings.chunk_size,
        "chunk_overlap": settings.chunk_overlap,
        "rag_top_k": settings.rag_top_k,
        "rag_min_similarity": settings.rag_min_similarity,
        "runtime_hf_token": "",
        "active_chat_session_id": None,
        "selected_library_doc_id": None,
        "latest_summary_id": None,
        "latest_summary_md": "",
        "latest_comparison": None,
        "latest_gap_report": None,
        "latest_extraction": None,
        "latest_assistant_response": None,
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val


@st.cache_resource
def get_repository() -> ResearchRepository:
    return ResearchRepository()


@st.cache_resource
def get_embedding_manager(model_name: str) -> EmbeddingManager:
    return EmbeddingManager(model_name=model_name)


@st.cache_resource
def get_vector_store(embedding_model_name: str) -> FAISSVectorStore:
    emb = get_embedding_manager(embedding_model_name)
    return FAISSVectorStore(embedding_manager=emb)


@st.cache_resource
def get_llm_service() -> LLMService:
    return LLMService()


def get_configured_llm_service() -> LLMService:
    """Return cached LLMService synced with any runtime API token entered in Settings."""
    svc = get_llm_service()
    runtime_token = st.session_state.get("runtime_hf_token", "").strip()
    if runtime_token:
        svc.set_api_token(runtime_token)
    return svc


@st.cache_resource
def get_document_processor() -> DocumentProcessor:
    return DocumentProcessor(repository=get_repository())


def get_rag_pipeline() -> RAGPipeline:
    return RAGPipeline(
        repository=get_repository(),
        vector_store=get_vector_store(st.session_state.embedding_model),
        llm_service=get_configured_llm_service(),
    )


def get_summarizer() -> PaperSummarizer:
    return PaperSummarizer(
        repository=get_repository(),
        llm_service=get_configured_llm_service(),
    )


def get_extractor() -> InformationExtractor:
    return InformationExtractor(
        repository=get_repository(),
        llm_service=get_configured_llm_service(),
    )


def get_comparator() -> PaperComparator:
    return PaperComparator(
        repository=get_repository(),
        llm_service=get_configured_llm_service(),
        extractor=get_extractor(),
    )


def get_gap_analyzer() -> ResearchGapAnalyzer:
    return ResearchGapAnalyzer(
        repository=get_repository(),
        llm_service=get_configured_llm_service(),
    )


def get_research_assistant() -> ResearchAssistant:
    return ResearchAssistant(
        rag_pipeline=get_rag_pipeline(),
        llm_service=get_configured_llm_service(),
    )


def get_report_generator() -> ReportGenerator:
    return ReportGenerator(repository=get_repository())
