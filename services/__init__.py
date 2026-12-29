"""Core services package for ResearchMind AI."""

from services.llm_service import LLMResult, LLMService
from services.schema_models import (
    AssistantResponse,
    Citation,
    ComparisonDimension,
    ComparisonResult,
    DocumentedLimitation,
    ExtractedPaperInfo,
    GapAnalysisReport,
    PaperProfile,
    RAGAnswer,
    SectionSummary,
    StructuredSummary,
)

__all__ = [
    "AssistantResponse",
    "Citation",
    "ComparisonDimension",
    "ComparisonResult",
    "DocumentedLimitation",
    "ExtractedPaperInfo",
    "GapAnalysisReport",
    "LLMResult",
    "LLMService",
    "PaperProfile",
    "RAGAnswer",
    "SectionSummary",
    "StructuredSummary",
]
