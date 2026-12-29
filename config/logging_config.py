"""Logging configuration with automatic API token redaction."""

from __future__ import annotations

import logging
import os
import re
from pathlib import Path
from typing import Optional

_SECRET_PATTERN = re.compile(r"(hf_[A-Za-z0-9]{10,}|Bearer\s+[A-Za-z0-9._\-]+)")


class SecretRedactionFilter(logging.Filter):
    """Prevents accidental leakage of HuggingFace tokens or auth headers in logs."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = _redact(record.msg)
        if record.args:
            if isinstance(record.args, tuple):
                record.args = tuple(
                    _redact(arg) if isinstance(arg, str) else arg
                    for arg in record.args
                )
            elif isinstance(record.args, dict):
                record.args = {
                    k: _redact(v) if isinstance(v, str) else v
                    for k, v in record.args.items()
                }
        return True


def _redact(text: str) -> str:
    masked = _SECRET_PATTERN.sub("[REDACTED_TOKEN]", text)
    env_token = os.getenv("HUGGINGFACEHUB_API_TOKEN", "").strip()
    if env_token and len(env_token) > 6 and env_token in masked:
        masked = masked.replace(env_token, "[REDACTED_TOKEN]")
    return masked


def setup_logging(level: str = "INFO", log_file: Optional[Path] = None) -> logging.Logger:
    """Configure root logger for ResearchMind AI once."""
    logger = logging.getLogger("researchmind")
    if logger.handlers:
        return logger

    logger.setLevel(getattr(logging, level.upper(), logging.INFO))
    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(formatter)
    stream_handler.addFilter(SecretRedactionFilter())
    logger.addHandler(stream_handler)

    if log_file is not None:
        try:
            log_file.parent.mkdir(parents=True, exist_ok=True)
            file_handler = logging.FileHandler(log_file, encoding="utf-8")
            file_handler.setFormatter(formatter)
            file_handler.addFilter(SecretRedactionFilter())
            logger.addHandler(file_handler)
        except OSError:
            pass

    logger.propagate = False
    return logger


def get_logger(name: str) -> logging.Logger:
    """Return a child logger under the researchmind namespace."""
    setup_logging()
    return logging.getLogger(f"researchmind.{name}")
