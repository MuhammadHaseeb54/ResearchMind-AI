"""Database package for ResearchMind AI (SQLite default, PostgreSQL-ready)."""

from database.db import Base, get_engine, get_session, init_db
from database.models import (
    ActivityLog,
    ChatMessage,
    ChatSession,
    Document,
    DocumentPage,
    ExportedReport,
    ExtractedInfo,
    GapAnalysis,
    PaperComparison,
    Summary,
)
from database.repository import ResearchRepository

__all__ = [
    "ActivityLog",
    "Base",
    "ChatMessage",
    "ChatSession",
    "Document",
    "DocumentPage",
    "ExportedReport",
    "ExtractedInfo",
    "GapAnalysis",
    "PaperComparison",
    "ResearchRepository",
    "Summary",
    "get_engine",
    "get_session",
    "init_db",
]
