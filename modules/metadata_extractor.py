"""PDF metadata, academic header, abstract, keywords, and section heading extraction."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Dict, List

from modules.pdf_extractor import ExtractedPage

# Common academic section heading patterns
_NUMBERED_HEADING_RE = re.compile(
    r"^(?:(?:[IVX]{1,5}|\d{1,2}(?:\.\d{1,2})?)\.?\s+)([A-Z][A-Za-z0-9\s\-:,/&()]{2,80})$"
)
_KNOWN_HEADINGS = {
    "abstract",
    "introduction",
    "background",
    "related work",
    "literature review",
    "preliminaries",
    "problem formulation",
    "problem statement",
    "methodology",
    "method",
    "methods",
    "proposed method",
    "proposed approach",
    "approach",
    "architecture",
    "model architecture",
    "system design",
    "experiments",
    "experimental setup",
    "experimental results",
    "evaluation",
    "results",
    "results and discussion",
    "discussion",
    "ablation study",
    "limitations",
    "threats to validity",
    "future work",
    "conclusion",
    "conclusions",
    "conclusion and future work",
    "acknowledgments",
    "acknowledgements",
    "references",
    "bibliography",
    "appendix",
}

_YEAR_RE = re.compile(r"\b(19[7-9]\d|20[0-3]\d)\b")


@dataclass
class ExtractedMetadata:
    """Structured academic document metadata and section outline."""

    title: str
    authors: str = ""
    publication_year: str = ""
    abstract: str = ""
    keywords: str = ""
    sections: List[Dict[str, Any]] = field(default_factory=list)


class MetadataExtractor:
    """Extracts academic metadata and section boundaries without fabricating missing fields."""

    def extract(
        self,
        *,
        filename: str,
        raw_metadata: Dict[str, Any],
        pages: List[ExtractedPage],
    ) -> ExtractedMetadata:
        first_page_text = pages[0].text if pages else ""
        first_two_pages = "\n".join(p.text for p in pages[:2])

        title = self._extract_title(filename, raw_metadata, first_page_text)
        authors = self._extract_authors(raw_metadata, first_page_text, title)
        pub_year = self._extract_year(raw_metadata, first_two_pages)
        abstract = self._extract_abstract(first_two_pages)
        keywords = self._extract_keywords(raw_metadata, first_two_pages)
        sections = self._extract_sections(pages)

        return ExtractedMetadata(
            title=title,
            authors=authors,
            publication_year=pub_year,
            abstract=abstract,
            keywords=keywords,
            sections=sections,
        )

    @staticmethod
    def _extract_title(filename: str, raw_meta: Dict[str, Any], first_page: str) -> str:
        meta_title = (raw_meta.get("title") or "").strip()
        if (
            meta_title
            and len(meta_title) >= 6
            and not meta_title.lower().startswith(("microsoft word", "untitled", "arxiv:", "document"))
            and not meta_title.lower().endswith(".pdf")
        ):
            return meta_title[:300]

        # Heuristic: first meaningful title-like line(s) before Abstract/email/authors
        lines = [ln.strip() for ln in first_page.splitlines() if ln.strip()]
        candidates: List[str] = []
        for ln in lines[:10]:
            low = ln.lower()
            if low.startswith(("abstract", "arxiv:", "preprint", "published as", "proceedings of", "http")):
                continue
            if "@" in ln or len(ln) < 5:
                if candidates:
                    break
                continue
            if len(ln) > 160:
                if candidates:
                    break
                continue
            candidates.append(ln)
            if len(" ".join(candidates)) >= 25 and (len(candidates) >= 2 or len(ln) >= 30):
                break

        if candidates:
            return " ".join(candidates)[:300]

        return filename.rsplit(".", 1)[0].replace("_", " ").replace("-", " ").strip()

    @staticmethod
    def _extract_authors(raw_meta: Dict[str, Any], first_page: str, title: str) -> str:
        meta_author = (raw_meta.get("author") or "").strip()
        if meta_author and meta_author.lower() not in {"unknown", "none", "user", "admin"}:
            return meta_author[:400]

        # Look for lines immediately after the title and before "Abstract"
        lines = [ln.strip() for ln in first_page.splitlines() if ln.strip()]
        author_lines: List[str] = []
        passed_title = False
        for ln in lines[:18]:
            low = ln.lower()
            if low.startswith("abstract"):
                break
            if not passed_title:
                if title and title[:20].lower() in low:
                    passed_title = True
                continue
            if "@" in ln or any(
                w in low for w in ("university", "institute", "department", "laboratory", "google", "meta", "microsoft")
            ):
                continue
            if 4 <= len(ln) <= 120 and not re.search(r"\d{4}", ln):
                author_lines.append(ln)
            if len(author_lines) >= 2:
                break
        return ", ".join(author_lines)[:400]

    @staticmethod
    def _extract_year(raw_meta: Dict[str, Any], text: str) -> str:
        # Check text first (PDF creationDate is often when it was downloaded/compiled)
        header_sample = text[:2000]
        match = _YEAR_RE.search(header_sample)
        if match:
            return match.group(1)

        for key in ("creationDate", "modDate"):
            val = str(raw_meta.get(key) or "")
            m = _YEAR_RE.search(val)
            if m:
                return m.group(1)
        return ""

    @staticmethod
    def _extract_abstract(text: str) -> str:
        match = re.search(
            r"(?:^|\n)\s*abstract\s*[:.\-]?\s*\n?(.*?)(?:\n\s*(?:keywords|index terms|1\.?\s+introduction|i\.?\s+introduction|introduction)\b)",
            text,
            re.IGNORECASE | re.DOTALL,
        )
        if match:
            abstract = re.sub(r"\s+", " ", match.group(1)).strip()
            return abstract[:2500]
        return ""

    @staticmethod
    def _extract_keywords(raw_meta: Dict[str, Any], text: str) -> str:
        meta_kw = (raw_meta.get("keywords") or "").strip()
        if meta_kw:
            return meta_kw[:500]

        match = re.search(
            r"(?:keywords|index terms)\s*[:\-—]\s*(.+?)(?:\n\s*\n|\n\s*(?:1\.?\s+introduction|i\.?\s+introduction))",
            text,
            re.IGNORECASE | re.DOTALL,
        )
        if match:
            return re.sub(r"\s+", " ", match.group(1)).strip()[:500]
        return ""

    @classmethod
    def _extract_sections(cls, pages: List[ExtractedPage]) -> List[Dict[str, Any]]:
        """Detect section headings across pages and annotate each page's active heading."""
        sections: List[Dict[str, Any]] = []
        current_heading = "Front Matter"

        for page in pages:
            page_first_heading = ""
            lines = [ln.strip() for ln in page.text.splitlines() if ln.strip()]
            for ln in lines:
                heading = cls._detect_heading_line(ln)
                if heading:
                    current_heading = heading
                    if not page_first_heading:
                        page_first_heading = heading
                    sections.append(
                        {
                            "heading": heading,
                            "start_page": page.page_number,
                            "end_page": page.page_number,
                        }
                    )
            page.section_heading = page_first_heading or current_heading

        # Compute end_page for each section
        if sections:
            for idx in range(len(sections) - 1):
                next_start = sections[idx + 1]["start_page"]
                sections[idx]["end_page"] = max(sections[idx]["start_page"], next_start)
            sections[-1]["end_page"] = pages[-1].page_number if pages else sections[-1]["start_page"]
        elif pages:
            sections.append(
                {
                    "heading": "Full Document",
                    "start_page": 1,
                    "end_page": pages[-1].page_number,
                }
            )

        return sections

    @staticmethod
    def _detect_heading_line(line: str) -> str:
        if len(line) < 3 or len(line) > 85:
            return ""
        if line.endswith((".", ",", ";", "?", "!")):
            return ""
        normalized = re.sub(r"^\d+(?:\.\d+)*\.?\s*", "", line).strip().lower()
        normalized = re.sub(r"^[ivx]+\.?\s+", "", normalized).strip()
        if normalized in _KNOWN_HEADINGS:
            return line.strip()

        match = _NUMBERED_HEADING_RE.match(line)
        if match:
            words = match.group(1).split()
            if 1 <= len(words) <= 9 and not any(ch.isdigit() for ch in words[0]):
                return line.strip()
        return ""
