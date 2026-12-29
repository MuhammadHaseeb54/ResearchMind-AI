"""PDF text extraction, validation, corruption detection, and page image rendering via PyMuPDF."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from config.logging_config import get_logger

logger = get_logger("pdf_extractor")


class PDFValidationError(ValueError):
    """Raised when a PDF is corrupted, encrypted, empty, or invalid."""


@dataclass
class ExtractedPage:
    """Extracted text and provenance for a single PDF page (1-indexed)."""

    page_number: int
    text: str
    char_count: int
    used_ocr: bool = False
    section_heading: str = ""


@dataclass
class PDFExtractionResult:
    """Result of reading and extracting all pages from a PDF file."""

    file_path: Path
    page_count: int
    pages: List[ExtractedPage] = field(default_factory=list)
    raw_metadata: Dict[str, Any] = field(default_factory=dict)
    pages_needing_ocr: List[int] = field(default_factory=list)


class PDFExtractor:
    """Extracts page-wise text, metadata, and visual previews from academic PDFs."""

    def __init__(self, ocr_min_chars_per_page: int = 40) -> None:
        self.ocr_min_chars_per_page = ocr_min_chars_per_page

    @staticmethod
    def validate_pdf_bytes(data: bytes, filename: str, max_size_mb: int = 25) -> None:
        """Validate file extension, non-empty content, PDF signature, and max size."""
        if not filename.lower().endswith(".pdf"):
            raise PDFValidationError(f"Unsupported file type for '{filename}'. Only PDF files are allowed.")
        if not data:
            raise PDFValidationError(f"File '{filename}' is empty (0 bytes).")
        max_bytes = max_size_mb * 1024 * 1024
        if len(data) > max_bytes:
            size_mb = len(data) / (1024 * 1024)
            raise PDFValidationError(
                f"File '{filename}' is {size_mb:.1f} MB, exceeding the {max_size_mb} MB limit."
            )
        if not data[:1024].lstrip().startswith(b"%PDF-"):
            raise PDFValidationError(
                f"File '{filename}' does not have a valid PDF header and may be corrupted."
            )

    def extract(self, file_path: Path) -> PDFExtractionResult:
        """Extract page-wise text and raw PDF metadata using PyMuPDF (fitz)."""
        import pymupdf

        path = Path(file_path)
        if not path.exists():
            raise PDFValidationError(f"PDF file not found: {path}")

        try:
            doc = pymupdf.open(path)
        except Exception as exc:
            raise PDFValidationError(f"Corrupted or unreadable PDF '{path.name}': {exc}") from exc

        try:
            if doc.is_encrypted:
                raise PDFValidationError(
                    f"PDF '{path.name}' is password-protected/encrypted. Please upload an unlocked PDF."
                )
            if doc.page_count == 0:
                raise PDFValidationError(f"PDF '{path.name}' contains 0 pages.")

            raw_metadata = dict(doc.metadata or {})
            pages: List[ExtractedPage] = []
            pages_needing_ocr: List[int] = []

            for idx in range(doc.page_count):
                page = doc.load_page(idx)
                page_num = idx + 1
                # Column-aware academic layout extraction (handles both 1-col and 2-col IEEE/ACM/NeurIPS papers)
                text = self._extract_column_aware_text(page)
                cleaned_text = self._clean_page_text(text)
                char_count = len(cleaned_text)

                if char_count < self.ocr_min_chars_per_page:
                    pages_needing_ocr.append(page_num)

                pages.append(
                    ExtractedPage(
                        page_number=page_num,
                        text=cleaned_text,
                        char_count=char_count,
                        used_ocr=False,
                    )
                )

            return PDFExtractionResult(
                file_path=path,
                page_count=doc.page_count,
                pages=pages,
                raw_metadata=raw_metadata,
                pages_needing_ocr=pages_needing_ocr,
            )
        finally:
            doc.close()

    @staticmethod
    def render_page_image(file_path: Path, page_number: int = 1, dpi: int = 150) -> bytes:
        """Render a 1-indexed PDF page to PNG bytes for preview or OCR."""
        import pymupdf

        doc = pymupdf.open(file_path)
        try:
            page_idx = max(0, min(page_number - 1, doc.page_count - 1))
            page = doc.load_page(page_idx)
            zoom = dpi / 72.0
            pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False)
            return pix.tobytes("png")
        finally:
            doc.close()

    @staticmethod
    def get_page_count(file_path: Path) -> int:
        """Return total page count for a PDF file."""
        import pymupdf

        doc = pymupdf.open(file_path)
        try:
            return doc.page_count
        finally:
            doc.close()

    @staticmethod
    def _extract_column_aware_text(page) -> str:
        """Extract text blocks respecting 2-column academic paper layouts when detected."""
        blocks = page.get_text("blocks") or []
        text_blocks = [b for b in blocks if len(b) >= 7 and b[6] == 0 and str(b[4]).strip()]
        if not text_blocks:
            return (page.get_text("text", sort=True) or "").strip()

        page_width = float(page.rect.width or 612.0)
        mid_x = page_width / 2.0

        # Detect two-column layout: multiple narrow blocks strictly left and strictly right of midline
        left_narrow = [b for b in text_blocks if b[2] <= mid_x + 15 and (b[2] - b[0]) < page_width * 0.55]
        right_narrow = [b for b in text_blocks if b[0] >= mid_x - 15 and (b[2] - b[0]) < page_width * 0.55]

        if len(left_narrow) >= 2 and len(right_narrow) >= 2:
            top_spanning = []
            bottom_spanning = []
            left_col = []
            right_col = []
            col_top_y = min(b[1] for b in left_narrow + right_narrow)
            col_bottom_y = max(b[3] for b in left_narrow + right_narrow)

            for b in text_blocks:
                width = b[2] - b[0]
                if width >= page_width * 0.58:
                    if b[1] <= col_top_y + 10:
                        top_spanning.append(b)
                    elif b[1] >= col_bottom_y - 10:
                        bottom_spanning.append(b)
                    else:
                        left_col.append(b)
                elif (b[0] + b[2]) / 2.0 < mid_x:
                    left_col.append(b)
                else:
                    right_col.append(b)

            ordered = (
                sorted(top_spanning, key=lambda b: (round(b[1], 1), round(b[0], 1)))
                + sorted(left_col, key=lambda b: (round(b[1], 1), round(b[0], 1)))
                + sorted(right_col, key=lambda b: (round(b[1], 1), round(b[0], 1)))
                + sorted(bottom_spanning, key=lambda b: (round(b[1], 1), round(b[0], 1)))
            )
        else:
            ordered = sorted(text_blocks, key=lambda b: (round(b[1], 1), round(b[0], 1)))

        return "\n".join(str(b[4]).strip() for b in ordered).strip()

    @staticmethod
    def _clean_page_text(text: str) -> str:
        """Normalize line breaks and repair hyphenated line wraps."""
        if not text:
            return ""
        # Rejoin hyphenated words split across line breaks
        lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
        cleaned_lines: List[str] = []
        for line in lines:
            stripped = line.rstrip()
            if cleaned_lines and cleaned_lines[-1].endswith("-") and stripped and stripped[0].islower():
                cleaned_lines[-1] = cleaned_lines[-1][:-1] + stripped
            else:
                cleaned_lines.append(stripped)
        return "\n".join(cleaned_lines).strip()
