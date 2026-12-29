"""Headless Streamlit AppTest verification across app.py (all 11 pages) and legacy paper_sumerizer.py."""

from __future__ import annotations

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

PROJECT_ROOT = Path(__file__).resolve().parent.parent

ALL_APP_PAGES = [
    "app_pages/dashboard.py",
    "app_pages/upload_papers.py",
    "app_pages/paper_library.py",
    "app_pages/summarization.py",
    "app_pages/chat_with_paper.py",
    "app_pages/paper_comparison.py",
    "app_pages/research_gap.py",
    "app_pages/info_extraction.py",
    "app_pages/research_assistant.py",
    "app_pages/reports_exports.py",
    "app_pages/settings.py",
]


def test_main_app_and_all_eleven_pages_render_without_exceptions():
    at = AppTest.from_file(str(PROJECT_ROOT / "app.py"), default_timeout=20).run()
    assert not at.exception, f"Dashboard raised exception: {at.exception}"

    for page_path in ALL_APP_PAGES:
        at.switch_page(page_path).run()
        assert not at.exception, f"Page {page_path} raised exception: {at.exception}"


def test_legacy_paper_sumerizer_entrypoint_runs_cleanly():
    at = AppTest.from_file(str(PROJECT_ROOT / "paper_sumerizer.py"), default_timeout=20).run()
    assert not at.exception, f"paper_sumerizer.py raised exception: {at.exception}"
    # Verify original models and predefined papers are preserved
    model_options = at.selectbox[0].options
    assert "Zephyr-7B" in model_options
    assert "Flan-T5" in model_options
    assert "Mistral-7B" in model_options
    paper_options = at.selectbox[1].options
    assert "Attention Is All You Need" in paper_options
