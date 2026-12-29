"""End-to-end document ingestion orchestrator: validation, SHA-256 deduplication, PDF+OCR, metadata, DB persistence."""

from __future__ import annotations

import hashlib
import json
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

from config.logging_config import get_logger
from config.settings import AppSettings, get_settings
from database.models import Document
from database.repository import ResearchRepository
from modules.metadata_extractor import MetadataExtractor
from modules.ocr_processor import OCRProcessor
from modules.pdf_extractor import PDFExtractor, PDFValidationError

logger = get_logger("document_processor")


@dataclass
class IngestionResult:
    """Outcome of ingesting one uploaded PDF."""

    document: Optional[Document]
    is_duplicate: bool = False
    ocr_pages_processed: int = 0
    chunks_indexed: int = 0
    error: str = ""
    message: str = ""


class DocumentProcessor:
    """Coordinates secure upload, validation, extraction, OCR, persistence, and optional vector indexing."""

    def __init__(
        self,
        *,
        repository: ResearchRepository,
        settings: Optional[AppSettings] = None,
        pdf_extractor: Optional[PDFExtractor] = None,
        ocr_processor: Optional[OCRProcessor] = None,
        metadata_extractor: Optional[MetadataExtractor] = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.settings.ensure_directories()
        self.repository = repository
        self.pdf_extractor = pdf_extractor or PDFExtractor(
            ocr_min_chars_per_page=self.settings.ocr_min_chars_per_page
        )
        self.ocr_processor = ocr_processor or OCRProcessor()
        self.metadata_extractor = metadata_extractor or MetadataExtractor()

    @staticmethod
    def compute_sha256(data: bytes) -> str:
        return hashlib.sha256(data).hexdigest()

    @staticmethod
    def sanitize_filename(filename: str) -> str:
        """Remove path traversal characters and unsafe symbols from uploaded filenames."""
        base = Path(filename).name
        safe = re.sub(r"[^A-Za-z0-9._\- ]+", "_", base).strip()
        if not safe.lower().endswith(".pdf"):
            safe = f"{safe}.pdf"
        return safe[:180] or "research_paper.pdf"

    def process_upload(
        self,
        *,
        file_bytes: bytes,
        filename: str,
        enable_ocr: bool = True,
        index_callback: Optional[Callable[[Document], int]] = None,
        progress_callback: Optional[Callable[[float, str], None]] = None,
    ) -> IngestionResult:
        """Validate, deduplicate, extract, OCR, store in SQLite, and optionally index into FAISS."""
        start = time.perf_counter()

        def _report(pct: float, msg: str) -> None:
            if progress_callback:
                progress_callback(pct, msg)

        safe_name = self.sanitize_filename(filename)

        # 1. Validate file type, size, and PDF signature
        _report(0.05, f"Validating '{safe_name}'...")
        try:
            self.pdf_extractor.validate_pdf_bytes(
                file_bytes, safe_name, max_size_mb=self.settings.max_file_size_mb
            )
        except PDFValidationError as exc:
            logger.warning("Validation failed for '%s': %s", safe_name, exc)
            return IngestionResult(document=None, error=str(exc))

        # 2. Duplicate detection via SHA-256 hash
        file_hash = self.compute_sha256(file_bytes)
        existing = self.repository.get_document_by_hash(file_hash)
        if existing is not None:
            _report(1.0, f"Duplicate detected: already in library as '{existing.title}'.")
            return IngestionResult(
                document=existing,
                is_duplicate=True,
                chunks_indexed=existing.chunk_count,
                message=f"Duplicate paper detected (SHA-256 match). Reusing existing entry '{existing.title}'.",
            )

        # 3. Save safely to uploads directory
        _report(0.18, "Saving uploaded PDF securely...")
        stored_name = f"{file_hash[:12]}_{safe_name}"
        stored_path = self.settings.uploads_dir / stored_name
        stored_path.write_bytes(file_bytes)

        # 4. Extract page-wise text via PyMuPDF
        _report(0.35, "Extracting page-wise text and PDF metadata...")
        try:
            extraction = self.pdf_extractor.extract(stored_path)
        except PDFValidationError as exc:
            self._safe_unlink(stored_path)
            return IngestionResult(document=None, error=str(exc))
        except Exception as exc:
            self._safe_unlink(stored_path)
            logger.exception("Unexpected PDF extraction error for '%s'", safe_name)
            return IngestionResult(document=None, error=f"Failed to parse PDF: {exc}")

        # 5. OCR fallback for scanned pages
        ocr_pages_done = 0
        if enable_ocr and extraction.pages_needing_ocr:
            _report(
                0.55,
                f"Running OCR on {len(extraction.pages_needing_ocr)} scanned/low-text page(s)...",
            )
            ocr_results = self.ocr_processor.ocr_pdf_pages(
                stored_path, extraction.pages_needing_ocr
            )
            ocr_map = {pnum: text for pnum, text in ocr_results}
            for page in extraction.pages:
                ocr_text = ocr_map.get(page.page_number, "")
                if ocr_text and len(ocr_text) > page.char_count:
                    page.text = ocr_text
                    page.char_count = len(ocr_text)
                    page.used_ocr = True
                    ocr_pages_done += 1

        total_chars = sum(p.char_count for p in extraction.pages)
        if total_chars == 0:
            self._safe_unlink(stored_path)
            return IngestionResult(
                document=None,
                error=(
                    f"PDF '{safe_name}' contains no extractable text even after OCR. "
                    "It may be blank or corrupted."
                ),
            )

        # 6. Extract academic metadata & headings/sections
        _report(0.72, "Extracting title, authors, abstract, and section structure...")
        meta = self.metadata_extractor.extract(
            filename=safe_name,
            raw_metadata=extraction.raw_metadata,
            pages=extraction.pages,
        )

        # Persist processed JSON artifact for inspection/debugging
        processed_path = self.settings.processed_dir / f"{file_hash[:12]}.json"
        processed_payload = {
            "file_hash": file_hash,
            "filename": safe_name,
            "title": meta.title,
            "authors": meta.authors,
            "publication_year": meta.publication_year,
            "sections": meta.sections,
            "pages": [
                {
                    "page_number": p.page_number,
                    "char_count": p.char_count,
                    "used_ocr": p.used_ocr,
                    "section_heading": p.section_heading,
                    "text": p.text,
                }
                for p in extraction.pages
            ],
        }
        processed_path.write_text(
            json.dumps(processed_payload, ensure_ascii=False, indent=2), encoding="utf-8"
        )

        # 7. Store document and pages in SQLite
        _report(0.84, "Saving document records to database...")
        elapsed = time.perf_counter() - start
        document = self.repository.create_document(
            file_hash=file_hash,
            filename=safe_name,
            stored_path=str(stored_path),
            file_size_bytes=len(file_bytes),
            title=meta.title,
            authors=meta.authors,
            publication_year=meta.publication_year,
            abstract=meta.abstract,
            keywords=meta.keywords,
            sections=meta.sections,
            pdf_metadata=extraction.raw_metadata,
            pages=[
                {
                    "page_number": p.page_number,
                    "text": p.text,
                    "used_ocr": p.used_ocr,
                    "section_heading": p.section_heading,
                }
                for p in extraction.pages
            ],
            processing_time_sec=elapsed,
        )

        # 8. Build vector index chunks if callback provided
        chunks_indexed = 0
        if index_callback is not None:
            _report(0.92, "Chunking text and generating semantic embeddings for FAISS...")
            try:
                chunks_indexed = index_callback(document)
                self.repository.mark_document_indexed(document.id, chunks_indexed)
            except Exception as exc:
                logger.exception("Indexing failed for document #%d", document.id)
                return IngestionResult(
                    document=document,
                    is_duplicate=False,
                    ocr_pages_processed=ocr_pages_done,
                    chunks_indexed=0,
                    message=(
                        f"Processed '{document.title}' ({document.page_count} pages), "
                        f"but vector indexing encountered an issue: {exc}"
                    ),
                )

        _report(1.0, f"Completed processing '{document.title}'.")
        return IngestionResult(
            document=document,
            is_duplicate=False,
            ocr_pages_processed=ocr_pages_done,
            chunks_indexed=chunks_indexed,
            message=(
                f"Successfully processed '{document.title}' "
                f"({document.page_count} pages, {chunks_indexed} indexed chunks)."
            ),
        )

    @staticmethod
    def _safe_unlink(path: Path) -> None:
        try:
            if path.exists():
                path.unlink()
        except OSError:
            pass
