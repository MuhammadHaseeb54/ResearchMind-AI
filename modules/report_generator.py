"""Professional multi-format report generator (PDF via ReportLab, DOCX via python-docx, Markdown, TXT)."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
from xml.sax.saxutils import escape as xml_escape

from config.settings import AppSettings, get_settings
from database.models import Document
from database.repository import ResearchRepository


@dataclass
class ReportPayload:
    """Unified report content bundle exported to PDF, DOCX, Markdown, or TXT."""

    title: str
    generated_by: str = "ResearchMind AI"
    model_name: str = ""
    document_info: Dict[str, str] = field(default_factory=dict)
    executive_summary: str = ""
    research_problem: str = ""
    objectives: str = ""
    methodology: str = ""
    datasets_and_models: str = ""
    results: str = ""
    contributions: List[str] = field(default_factory=list)
    limitations: List[str] = field(default_factory=list)
    future_work: List[str] = field(default_factory=list)
    ai_insights: List[str] = field(default_factory=list)
    extra_sections: Dict[str, str] = field(default_factory=dict)
    citations: List[str] = field(default_factory=list)
    document_ids: List[int] = field(default_factory=list)


class ReportGenerator:
    """Creates professionally formatted PDF, DOCX, Markdown, and TXT research reports."""

    def __init__(
        self,
        *,
        repository: Optional[ResearchRepository] = None,
        settings: Optional[AppSettings] = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.settings.ensure_directories()
        self.repository = repository

    @staticmethod
    def build_payload_from_document(
        document: Document,
        *,
        summary_data: Optional[Dict[str, Any]] = None,
        extraction_data: Optional[Dict[str, Any]] = None,
        gap_data: Optional[Dict[str, Any]] = None,
        comparison_data: Optional[Dict[str, Any]] = None,
        model_name: str = "",
    ) -> ReportPayload:
        """Assemble a complete ReportPayload from saved document metadata and analyses."""
        s = summary_data or {}
        e = extraction_data or {}
        g = gap_data or {}

        doc_info = {
            "Paper Title": document.title,
            "Filename": document.filename,
            "Authors": document.authors or ", ".join(e.get("authors", [])) or "Not specified",
            "Publication Year": document.publication_year or e.get("publication_year", "Not specified"),
            "Pages": str(document.page_count),
            "Word Count": f"{document.word_count:,}",
            "OCR Pages": str(document.ocr_pages_count),
            "Analysis Model": model_name or "ResearchMind AI",
        }

        ds_parts: List[str] = []
        if s.get("dataset_information"):
            ds_parts.append(f"Datasets: {s['dataset_information']}")
        elif e.get("dataset_names"):
            ds_parts.append(f"Datasets: {', '.join(e['dataset_names'])}")
        if s.get("algorithms_and_models"):
            ds_parts.append(f"Algorithms & Models: {', '.join(s['algorithms_and_models'])}")
        elif e.get("model_architectures") or e.get("algorithms"):
            combined = list(dict.fromkeys(e.get("model_architectures", []) + e.get("algorithms", [])))
            ds_parts.append(f"Algorithms & Models: {', '.join(combined)}")
        if s.get("evaluation_metrics") or e.get("evaluation_metrics"):
            metrics = s.get("evaluation_metrics") or e.get("evaluation_metrics") or []
            ds_parts.append(f"Evaluation Metrics: {', '.join(metrics)}")

        ai_insights: List[str] = []
        if s.get("overall_significance"):
            ai_insights.append(f"Significance: {s['overall_significance']}")
        if g.get("suggested_research_directions"):
            ai_insights.extend(
                f"Research Direction: {d}" for d in g["suggested_research_directions"][:5]
            )
        if comparison_data and comparison_data.get("research_insights"):
            ai_insights.extend(
                f"Comparative Insight: {i}" for i in comparison_data["research_insights"][:5]
            )

        citations: List[str] = []
        pages = s.get("supporting_pages") or list(range(1, document.page_count + 1))
        if pages:
            citations.append(
                f"{document.filename} — Pages covered: {min(pages)}–{max(pages)} (Total {document.page_count} pages)"
            )
        for lim in g.get("explicit_limitations", [])[:6]:
            p_str = ", ".join(map(str, lim.get("page_numbers", [])))
            citations.append(f"[{lim.get('paper_title', document.title)}, p. {p_str}] {lim.get('statement', '')}")

        extra_sections: Dict[str, str] = {}
        if s.get("section_summaries"):
            sec_lines = []
            for sec in s["section_summaries"]:
                pr = f" (Pages {sec.get('page_range', '')})" if sec.get("page_range") else ""
                sec_lines.append(f"- {sec.get('heading', 'Section')}{pr}: {sec.get('summary', '')}")
            extra_sections["Section-Wise Summary"] = "\n".join(sec_lines)
        if e.get("references"):
            extra_sections["Extracted References"] = "\n".join(
                f"{idx}. {ref}" for idx, ref in enumerate(e["references"][:15], start=1)
            )

        return ReportPayload(
            title=f"Research Analysis Report — {document.title}",
            model_name=model_name,
            document_info=doc_info,
            executive_summary=s.get("executive_overview") or document.abstract or "Not available.",
            research_problem=s.get("research_problem") or "Not explicitly stated in the provided text.",
            objectives=s.get("research_objectives")
            or "; ".join(e.get("research_objectives", []))
            or "Not explicitly stated in the provided text.",
            methodology=s.get("research_methodology")
            or e.get("methodology")
            or "Not explicitly stated in the provided text.",
            datasets_and_models="\n".join(ds_parts) or "Not explicitly stated in the provided text.",
            results=s.get("important_results")
            or "; ".join(e.get("experimental_results", []))
            or "Not explicitly stated in the provided text.",
            contributions=s.get("main_contributions") or [],
            limitations=s.get("limitations") or e.get("limitations") or [],
            future_work=s.get("future_research_directions") or e.get("future_work") or [],
            ai_insights=ai_insights,
            extra_sections=extra_sections,
            citations=citations,
            document_ids=[document.id],
        )

    def export(
        self,
        payload: ReportPayload,
        report_format: str,
        *,
        output_dir: Optional[Path] = None,
        save_record: bool = True,
    ) -> Path:
        """Generate and write a report in 'pdf', 'docx', 'md', or 'txt' format."""
        fmt = report_format.lower().strip().lstrip(".")
        if fmt not in {"pdf", "docx", "md", "txt"}:
            raise ValueError(f"Unsupported report format '{report_format}'. Choose pdf, docx, md, or txt.")

        target_dir = Path(output_dir or self.settings.exports_dir)
        target_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        slug = re.sub(r"[^A-Za-z0-9_\-]+", "_", payload.title)[:60].strip("_") or "research_report"
        file_path = target_dir / f"{slug}_{stamp}.{fmt}"

        if fmt == "md":
            file_path.write_text(self.render_markdown(payload), encoding="utf-8")
        elif fmt == "txt":
            file_path.write_text(self.render_text(payload), encoding="utf-8")
        elif fmt == "docx":
            self._write_docx(payload, file_path)
        elif fmt == "pdf":
            self._write_pdf(payload, file_path)

        if save_record and self.repository is not None:
            self.repository.save_exported_report(
                title=payload.title,
                report_format=fmt,
                file_path=str(file_path),
                document_ids=payload.document_ids,
            )

        return file_path

    # ------------------------------------------------------------------
    # Markdown & Plain Text Renderers
    # ------------------------------------------------------------------
    @staticmethod
    def render_markdown(payload: ReportPayload) -> str:
        generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        lines = [
            f"# {payload.title}",
            f"*Generated by {payload.generated_by} on {generated_at}*",
            "",
            "## Document Information",
            "| Field | Value |",
            "| --- | --- |",
        ]
        for k, v in payload.document_info.items():
            lines.append(f"| {k} | {str(v).replace('|', '/')} |")

        def _sec(heading: str, body: str) -> None:
            lines.extend(["", f"## {heading}", body or "Not specified."])

        def _list_sec(heading: str, items: List[str]) -> None:
            lines.extend(["", f"## {heading}"])
            if items:
                lines.extend(f"- {item}" for item in items)
            else:
                lines.append("- Not explicitly stated in the provided text.")

        _sec("Executive Summary", payload.executive_summary)
        _sec("Research Problem", payload.research_problem)
        _sec("Objectives", payload.objectives)
        _sec("Methodology", payload.methodology)
        _sec("Datasets, Algorithms, and Models", payload.datasets_and_models)
        _sec("Key Results", payload.results)
        _list_sec("Main Contributions", payload.contributions)
        _list_sec("Documented Limitations", payload.limitations)
        _list_sec("Future Work", payload.future_work)
        _list_sec("AI-Generated Insights & Interpretation", payload.ai_insights)

        for heading, content in payload.extra_sections.items():
            _sec(heading, content)

        _list_sec("Source Citations", payload.citations)
        return "\n".join(lines).strip() + "\n"

    @staticmethod
    def render_text(payload: ReportPayload) -> str:
        generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        sep = "=" * 76
        lines = [
            sep,
            payload.title.upper(),
            f"Generated by {payload.generated_by} | {generated_at}",
            sep,
            "",
            "DOCUMENT INFORMATION",
            "-" * 40,
        ]
        for k, v in payload.document_info.items():
            lines.append(f"{k}: {v}")

        def _sec(heading: str, body: str) -> None:
            lines.extend(["", heading.upper(), "-" * 40, body or "Not specified."])

        def _list_sec(heading: str, items: List[str]) -> None:
            lines.extend(["", heading.upper(), "-" * 40])
            if items:
                lines.extend(f"  * {item}" for item in items)
            else:
                lines.append("  * Not explicitly stated in the provided text.")

        _sec("Executive Summary", payload.executive_summary)
        _sec("Research Problem", payload.research_problem)
        _sec("Objectives", payload.objectives)
        _sec("Methodology", payload.methodology)
        _sec("Datasets, Algorithms, and Models", payload.datasets_and_models)
        _sec("Key Results", payload.results)
        _list_sec("Main Contributions", payload.contributions)
        _list_sec("Documented Limitations", payload.limitations)
        _list_sec("Future Work", payload.future_work)
        _list_sec("AI-Generated Insights", payload.ai_insights)

        for heading, content in payload.extra_sections.items():
            _sec(heading, content)

        _list_sec("Source Citations", payload.citations)
        return "\n".join(lines).strip() + "\n"

    # ------------------------------------------------------------------
    # DOCX Generator (python-docx)
    # ------------------------------------------------------------------
    @staticmethod
    def _write_docx(payload: ReportPayload, file_path: Path) -> None:
        from docx import Document as DocxDocument
        from docx.shared import Pt, RGBColor

        doc = DocxDocument()
        title_p = doc.add_heading(payload.title, level=0)
        for run in title_p.runs:
            run.font.color.rgb = RGBColor(0x1E, 0x3A, 0x8A)

        meta_p = doc.add_paragraph(
            f"Generated by {payload.generated_by} on {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}"
        )
        meta_p.runs[0].font.size = Pt(9.5)
        meta_p.runs[0].font.color.rgb = RGBColor(0x64, 0x74, 0x8B)

        if payload.document_info:
            doc.add_heading("Document Information", level=1)
            table = doc.add_table(rows=1, cols=2)
            table.style = "Light Grid Accent 1"
            hdr = table.rows[0].cells
            hdr[0].text = "Field"
            hdr[1].text = "Value"
            for k, v in payload.document_info.items():
                row = table.add_row().cells
                row[0].text = str(k)
                row[1].text = str(v)

        def _add_section(heading: str, text: str) -> None:
            doc.add_heading(heading, level=1)
            doc.add_paragraph(text or "Not specified.")

        def _add_bullets(heading: str, items: List[str]) -> None:
            doc.add_heading(heading, level=1)
            if items:
                for item in items:
                    doc.add_paragraph(str(item), style="List Bullet")
            else:
                doc.add_paragraph("Not explicitly stated in the provided text.")

        _add_section("Executive Summary", payload.executive_summary)
        _add_section("Research Problem", payload.research_problem)
        _add_section("Objectives", payload.objectives)
        _add_section("Methodology", payload.methodology)
        _add_section("Datasets, Algorithms, and Models", payload.datasets_and_models)
        _add_section("Key Results", payload.results)
        _add_bullets("Main Contributions", payload.contributions)
        _add_bullets("Documented Limitations", payload.limitations)
        _add_bullets("Future Work", payload.future_work)
        _add_bullets("AI-Generated Insights", payload.ai_insights)

        for heading, content in payload.extra_sections.items():
            _add_section(heading, content)

        _add_bullets("Source Citations", payload.citations)
        doc.save(str(file_path))

    # ------------------------------------------------------------------
    # PDF Generator (ReportLab)
    # ------------------------------------------------------------------
    @staticmethod
    def _write_pdf(payload: ReportPayload, file_path: Path) -> None:
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import LETTER
        from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
        from reportlab.lib.units import inch
        from reportlab.platypus import (
            Paragraph,
            SimpleDocTemplate,
            Spacer,
            Table,
            TableStyle,
        )

        doc = SimpleDocTemplate(
            str(file_path),
            pagesize=LETTER,
            leftMargin=0.75 * inch,
            rightMargin=0.75 * inch,
            topMargin=0.75 * inch,
            bottomMargin=0.75 * inch,
            title=payload.title,
            author=payload.generated_by,
        )

        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            "RMTitle",
            parent=styles["Title"],
            fontName="Helvetica-Bold",
            fontSize=18,
            leading=22,
            textColor=colors.HexColor("#1E3A8A"),
            spaceAfter=6,
        )
        subtitle_style = ParagraphStyle(
            "RMSubtitle",
            parent=styles["Normal"],
            fontSize=9,
            textColor=colors.HexColor("#64748B"),
            spaceAfter=14,
        )
        h1_style = ParagraphStyle(
            "RMHeading",
            parent=styles["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=12.5,
            leading=16,
            textColor=colors.HexColor("#4F46E5"),
            spaceBefore=12,
            spaceAfter=5,
        )
        body_style = ParagraphStyle(
            "RMBody",
            parent=styles["Normal"],
            fontSize=10,
            leading=14,
            textColor=colors.HexColor("#0F172A"),
            spaceAfter=6,
        )
        bullet_style = ParagraphStyle(
            "RMBullet",
            parent=body_style,
            leftIndent=14,
            bulletIndent=4,
            spaceAfter=4,
        )

        story: List[Any] = [
            Paragraph(xml_escape(payload.title), title_style),
            Paragraph(
                f"Generated by {xml_escape(payload.generated_by)} | "
                f"{datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
                subtitle_style,
            ),
        ]

        if payload.document_info:
            story.append(Paragraph("Document Information", h1_style))
            table_data = [
                [
                    Paragraph("<b>Field</b>", body_style),
                    Paragraph("<b>Value</b>", body_style),
                ]
            ]
            for k, v in payload.document_info.items():
                table_data.append(
                    [
                        Paragraph(xml_escape(str(k)), body_style),
                        Paragraph(xml_escape(str(v)), body_style),
                    ]
                )
            tbl = Table(table_data, colWidths=[1.9 * inch, 5.1 * inch])
            tbl.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EEF2FF")),
                        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ("TOPPADDING", (0, 0), (-1, -1), 5),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                    ]
                )
            )
            story.append(tbl)
            story.append(Spacer(1, 8))

        def _add_sec(heading: str, content: str) -> None:
            story.append(Paragraph(xml_escape(heading), h1_style))
            safe_body = xml_escape(content or "Not specified.").replace("\n", "<br/>")
            story.append(Paragraph(safe_body, body_style))

        def _add_list(heading: str, items: List[str]) -> None:
            story.append(Paragraph(xml_escape(heading), h1_style))
            if items:
                for item in items:
                    story.append(Paragraph(f"&bull; {xml_escape(str(item))}", bullet_style))
            else:
                story.append(
                    Paragraph("Not explicitly stated in the provided text.", body_style)
                )

        _add_sec("Executive Summary", payload.executive_summary)
        _add_sec("Research Problem", payload.research_problem)
        _add_sec("Objectives", payload.objectives)
        _add_sec("Methodology", payload.methodology)
        _add_sec("Datasets, Algorithms, and Models", payload.datasets_and_models)
        _add_sec("Key Results", payload.results)
        _add_list("Main Contributions", payload.contributions)
        _add_list("Documented Limitations", payload.limitations)
        _add_list("Future Work", payload.future_work)
        _add_list("AI-Generated Insights", payload.ai_insights)

        for heading, content in payload.extra_sections.items():
            _add_sec(heading, content)

        _add_list("Source Citations", payload.citations)
        doc.build(story)
