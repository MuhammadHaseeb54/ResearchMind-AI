"""Configuration package for ResearchMind AI."""

from config.settings import (
    AppSettings,
    EMBEDDING_MODELS,
    MODEL_REGISTRY,
    PREDEFINED_PAPERS,
    SUMMARY_STYLES,
    get_settings,
)

__all__ = [
    "AppSettings",
    "EMBEDDING_MODELS",
    "MODEL_REGISTRY",
    "PREDEFINED_PAPERS",
    "SUMMARY_STYLES",
    "get_settings",
]
