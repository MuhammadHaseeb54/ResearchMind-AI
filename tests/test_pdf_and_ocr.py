"""Tests for PDF validation, PyMuPDF page extraction, OCR, metadata extraction, and deduplication."""

from __future__ import annotations

import json

import pytest

from modules.document_processor import DocumentProcessor
from modules.metadata_extractor import MetadataExtractor
from modules.ocr_processor import OCRProcessor
from modules.pdf_extractor import PDFExtractor, PDFValidationError


def test_pdf_validation_rejects_bad_files():
    with pytest.raises(PDFValidationError):
        PDFExtractor.validate_pdf_bytes(b"%PDF-1.4 data", "notes.txt")
    with pytest.raises(PDFValidationError):
        PDFExtractor.validate_pdf_bytes(b"", "empty.pdf")
    with pytest.raises(PDFValidationError):
        PDFExtractor.validate_pdf_bytes(b"NOT_A_PDF_HEADER", "corrupt.pdf")
    with pytest.raises(PDFValidationError):
        PDFExtractor.validate_pdf_bytes(b"%PDF-1.4" + b"0" * (2 * 1024 * 1024), "big.pdf", max_size_mb=1)


def test_pdf_page_extraction_and_metadata(sample_pdfs):
    extractor = PDFExtractor()
    result = extractor.extract(sample_pdfs["paper_a"])

    assert result.page_count == 3
    assert len(result.pages) == 3
    assert result.pages[0].page_number == 1
    assert result.pages[2].page_number == 3
    assert "SparseGraphFormer" in result.pages[0].text
    assert "48.6" in result.pages[2].text

    meta = MetadataExtractor().extract(
        filename="paper_a.pdf",
        raw_metadata=result.raw_metadata,
        pages=result.pages,
    )
    assert "SparseGraphFormer" in meta.title
    assert "Alice Chen" in meta.authors
    assert meta.publication_year == "2025"
    assert "quadratic" in meta.abstract.lower()
    assert len(meta.sections) >= 3


def test_ocr_on_scanned_pdf(sample_pdfs):
    extractor = PDFExtractor(ocr_min_chars_per_page=30)
    raw = extractor.extract(sample_pdfs["scanned"])
    assert raw.pages_needing_ocr == [1]

    ocr = OCRProcessor()
    assert ocr.backend_name in {"rapidocr", "tesseract", "windows_ocr"}
    ocr_results = ocr.ocr_pdf_pages(sample_pdfs["scanned"], [1])
    assert len(ocr_results) == 1
    page_num, extracted_text = ocr_results[0]
    assert page_num == 1
    assert any(
        token in extracted_text.lower()
        for token in ("scanned", "research", "transformer", "accuracy", "cifar")
    ), f"Unexpected OCR output: {extracted_text!r}"


def test_document_processor_deduplication_and_persistence(temp_settings, repository, sample_pdfs):
    processor = DocumentProcessor(repository=repository, settings=temp_settings)
    raw_bytes = sample_pdfs["paper_a"].read_bytes()

    first = processor.process_upload(file_bytes=raw_bytes, filename="../unsafe/paper_a.pdf", enable_ocr=False)
    assert first.error == ""
    assert not first.is_duplicate
    assert first.document is not None
    assert first.document.filename == "paper_a.pdf"
    assert first.document.page_count == 3

    # Upload exact duplicate -> detected by SHA-256
    second = processor.process_upload(file_bytes=raw_bytes, filename="paper_a_copy.pdf", enable_ocr=False)
    assert second.is_duplicate
    assert second.document is not None
    assert second.document.id == first.document.id

    pages = repository.get_document_pages(first.document.id)
    assert len(pages) == 3
    assert [p.page_number for p in pages] == [1, 2, 3]
    sections = json.loads(first.document.sections_json)
    assert len(sections) >= 1
