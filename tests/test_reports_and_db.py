"""Tests for multi-format report generation (PDF, DOCX, MD, TXT), SQLite persistence, and log redaction."""

from __future__ import annotations

import logging

import pymupdf
from docx import Document as DocxDocument

from config.logging_config import SecretRedactionFilter
from database.repository import ResearchRepository
from modules.report_generator import ReportGenerator
from modules.summarizer import PaperSummarizer


def test_report_generation_all_four_formats(ingested_workspace):
    repo = ingested_workspace["repo"]
    settings = ingested_workspace["settings"]
    doc_a = ingested_workspace["doc_a"]

    summarizer = PaperSummarizer(repository=repo, llm_service=ingested_workspace["llm"])
    summary_obj, _ = summarizer.summarize_document(doc_a, save_to_db=True)

    payload = ReportGenerator.build_payload_from_document(
        doc_a,
        summary_data=summary_obj.model_dump(),
        model_name="Zephyr-7B",
    )
    gen = ReportGenerator(repository=repo, settings=settings)

    # 1. PDF
    pdf_path = gen.export(payload, "pdf")
    assert pdf_path.exists() and pdf_path.stat().st_size > 1000
    pdf_doc = pymupdf.open(pdf_path)
    pdf_text = "\n".join(p.get_text() for p in pdf_doc)
    pdf_doc.close()
    assert "SparseGraphFormer" in pdf_text
    assert "Executive Summary" in pdf_text

    # 2. DOCX
    docx_path = gen.export(payload, "docx")
    assert docx_path.exists() and docx_path.stat().st_size > 1000
    docx_obj = DocxDocument(str(docx_path))
    docx_text = "\n".join(p.text for p in docx_obj.paragraphs)
    assert "SparseGraphFormer" in docx_text

    # 3. Markdown
    md_path = gen.export(payload, "md")
    md_text = md_path.read_text(encoding="utf-8")
    assert "# Research Analysis Report" in md_text
    assert "## Methodology" in md_text

    # 4. TXT
    txt_path = gen.export(payload, "txt")
    txt_text = txt_path.read_text(encoding="utf-8")
    assert "EXECUTIVE SUMMARY" in txt_text

    assert len(repo.list_exported_reports()) == 4


def test_database_persistence_across_repository_instances(ingested_workspace):
    settings = ingested_workspace["settings"]
    # Open a brand-new repository instance pointing at the same SQLite DB
    fresh_repo = ResearchRepository(database_url=settings.database_url)
    stats = fresh_repo.get_dashboard_stats()
    assert stats["total_documents"] == 2
    assert stats["indexed_documents"] == 2
    assert stats["total_pages"] == 5


def test_secret_redaction_filter_masks_hf_tokens():
    flt = SecretRedactionFilter()
    rec = logging.LogRecord(
        name="test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="Failed auth with token hf_AbCdEfGhIjKlMnOpQrStUvWxYz123456",
        args=(),
        exc_info=None,
    )
    flt.filter(rec)
    assert "hf_AbCdEfGhIj" not in rec.msg
    assert "[REDACTED_TOKEN]" in rec.msg
