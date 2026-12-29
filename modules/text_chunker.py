"""Page-aware and section-aware text chunking preserving document and page provenance."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Dict, List, Sequence


@dataclass
class DocumentChunk:
    """Single text chunk carrying full document and page citation metadata."""

    chunk_id: str
    document_id: int
    filename: str
    paper_title: str
    page_number: int
    section_heading: str
    chunk_index: int
    text: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "DocumentChunk":
        return cls(
            chunk_id=str(data["chunk_id"]),
            document_id=int(data["document_id"]),
            filename=str(data["filename"]),
            paper_title=str(data.get("paper_title", data["filename"])),
            page_number=int(data["page_number"]),
            section_heading=str(data.get("section_heading", "")),
            chunk_index=int(data.get("chunk_index", 0)),
            text=str(data["text"]),
        )


class TextChunker:
    """Splits page-wise text into overlapping chunks without ever losing page numbers."""

    def __init__(self, chunk_size: int = 1000, chunk_overlap: int = 200) -> None:
        if chunk_size < 100:
            raise ValueError("chunk_size must be at least 100 characters.")
        if chunk_overlap < 0 or chunk_overlap >= chunk_size:
            raise ValueError("chunk_overlap must be >= 0 and smaller than chunk_size.")
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self._splitter = self._build_splitter()

    def _build_splitter(self):
        try:
            from langchain_text_splitters import RecursiveCharacterTextSplitter

            return RecursiveCharacterTextSplitter(
                chunk_size=self.chunk_size,
                chunk_overlap=self.chunk_overlap,
                separators=["\n\n", "\n", ". ", "? ", "! ", "; ", ", ", " ", ""],
                length_function=len,
                is_separator_regex=False,
            )
        except ImportError:
            return None

    def split_text(self, text: str) -> List[str]:
        cleaned = (text or "").strip()
        if not cleaned:
            return []
        if self._splitter is not None:
            return [c.strip() for c in self._splitter.split_text(cleaned) if c.strip()]

        # Pure-Python fallback recursive splitter
        chunks: List[str] = []
        step = max(1, self.chunk_size - self.chunk_overlap)
        start = 0
        while start < len(cleaned):
            piece = cleaned[start : start + self.chunk_size].strip()
            if piece:
                chunks.append(piece)
            start += step
        return chunks

    def chunk_pages(
        self,
        *,
        document_id: int,
        filename: str,
        paper_title: str,
        pages: Sequence[Any],
    ) -> List[DocumentChunk]:
        """Chunk each page individually while tracking mid-page section headings and exact page numbers."""
        from modules.metadata_extractor import MetadataExtractor

        all_chunks: List[DocumentChunk] = []
        global_idx = 0
        running_section = "Front Matter"

        for page in pages:
            page_num = int(getattr(page, "page_number", None) or page["page_number"])
            text = (
                getattr(page, "text", None)
                if hasattr(page, "text")
                else page.get("text", "")
            ) or ""
            page_fallback_section = (
                getattr(page, "section_heading", None)
                if hasattr(page, "section_heading")
                else page.get("section_heading", "")
            ) or ""
            if page_fallback_section and running_section == "Front Matter":
                running_section = page_fallback_section

            # Partition page text by detected section headings so each chunk inherits its true section
            section_blocks: List[tuple[str, str]] = []
            buf: List[str] = []
            active_heading = page_fallback_section or running_section

            for line in text.splitlines():
                detected = MetadataExtractor._detect_heading_line(line.strip())
                if detected:
                    if buf:
                        section_blocks.append((active_heading, "\n".join(buf).strip()))
                        buf = []
                    active_heading = detected
                    running_section = detected
                buf.append(line)
            if buf:
                section_blocks.append((active_heading, "\n".join(buf).strip()))

            for sec_heading, sec_text in section_blocks:
                pieces = self.split_text(sec_text)
                for piece in pieces:
                    chunk_id = f"doc{document_id}_p{page_num}_c{global_idx}"
                    all_chunks.append(
                        DocumentChunk(
                            chunk_id=chunk_id,
                            document_id=document_id,
                            filename=filename,
                            paper_title=paper_title or filename,
                            page_number=page_num,
                            section_heading=sec_heading,
                            chunk_index=global_idx,
                            text=piece,
                        )
                    )
                    global_idx += 1

        return all_chunks
