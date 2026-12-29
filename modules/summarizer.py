"""Intelligent hierarchical paper summarization + preserved legacy title-based summarization."""

from __future__ import annotations

import json
import re
import time
from typing import Any, Callable, Dict, List, Optional, Tuple

from config.logging_config import get_logger
from database.models import Document, DocumentPage
from database.repository import ResearchRepository
from prompts.templates import (
    FINAL_SUMMARY_PROMPT,
    LEGACY_TITLE_SUMMARY_PROMPT,
    SECTION_SUMMARY_PROMPT,
)
from services.llm_service import LLMService
from services.schema_models import SectionSummary, StructuredSummary

logger = get_logger("summarizer")

STYLE_INSTRUCTIONS: Dict[str, str] = {
    "Quick Summary": "Be ultra-concise and scannable. Highlight core problem, method, key result, and takeaway in 2-3 sentences per field.",
    "Detailed Summary": "Provide thorough, well-structured academic coverage preserving experimental numbers, datasets, ablations, and caveats.",
    "Technical Summary": "Use precise domain terminology. Focus deeply on model architecture, mathematical formulation, algorithms, hyperparameters, and metrics.",
    "Beginner-Friendly Summary": "Explain technical ideas in accessible, plain language with clear intuition while staying strictly faithful to the paper.",
    "Executive Summary": "Focus on high-level motivation, strategic significance, practical implications, headline outcomes, and key risks/limitations.",
    "Section-Wise Summary": "Emphasize clear section-by-section narrative flow alongside the structured research breakdown.",
}


class PaperSummarizer:
    """Hierarchical document summarizer with structured Pydantic output and legacy title support."""

    def __init__(
        self,
        *,
        repository: ResearchRepository,
        llm_service: LLMService,
    ) -> None:
        self.repository = repository
        self.llm_service = llm_service

    # ------------------------------------------------------------------
    # Preserved Legacy Title-Based Summarization (upgraded safely)
    # ------------------------------------------------------------------
    def summarize_by_title(
        self,
        *,
        paper_title: str,
        style: str = "Simple",
        model_name: str = "Zephyr-7B",
        save_to_db: bool = True,
    ) -> Tuple[str, bool, str]:
        """Preserves original paper_sumerizer.py title-based summarization with improved formatting."""
        start = time.perf_counter()
        prompt = LEGACY_TITLE_SUMMARY_PROMPT.format(paper_title=paper_title, style=style)

        def _fallback() -> str:
            return (
                f"### Quick Title Summary — {paper_title}\n\n"
                "> **Notice:** Remote HuggingFace LLM is currently unavailable (missing or unreachable API token). "
                "For full document-grounded analysis without relying on prior model memory, upload the paper PDF "
                "in **Upload Research Papers** and run **Document-Grounded Summarization**.\n\n"
                f"- **Requested paper:** {paper_title}\n"
                f"- **Requested style:** {style}\n"
                f"- **Selected model:** {model_name}\n"
            )

        res = self.llm_service.generate(
            prompt,
            model_name=model_name,
            temperature=0.5,
            max_new_tokens=700,
            fallback_fn=_fallback,
        )
        markdown = res.text

        if save_to_db:
            self.repository.save_summary(
                document_id=None,
                paper_title=paper_title,
                summary_type=f"Quick Title ({style})",
                model_name=res.model_name,
                is_grounded=False,
                structured_data={
                    "paper_title": paper_title,
                    "summary_type": f"Quick Title ({style})",
                    "mode": "legacy_title",
                    "used_fallback": res.used_fallback,
                },
                rendered_markdown=markdown,
                processing_time_sec=time.perf_counter() - start,
            )

        return markdown, res.used_fallback, res.fallback_reason

    # ------------------------------------------------------------------
    # Upgraded Document-Grounded Hierarchical Summarization
    # ------------------------------------------------------------------
    def summarize_document(
        self,
        document: Document,
        *,
        summary_type: str = "Detailed Summary",
        model_name: str = "Zephyr-7B",
        save_to_db: bool = True,
        progress_callback: Optional[Callable[[float, str], None]] = None,
    ) -> Tuple[StructuredSummary, str]:
        """Hierarchically summarize an uploaded PDF and return (StructuredSummary, markdown)."""
        start = time.perf_counter()

        def _report(pct: float, msg: str) -> None:
            if progress_callback:
                progress_callback(pct, msg)

        pages = self.repository.get_document_pages(document.id)
        if not pages:
            raise ValueError(f"Document #{document.id} has no extracted pages.")

        _report(0.10, "Grouping pages into document sections...")
        grouped_sections = self._group_pages_by_section(document, pages)
        spec = self.llm_service.get_model_spec(model_name)
        total_chars = sum(len(p.text or "") for p in pages)
        needs_hierarchical = (
            total_chars > int(spec.max_context_chars * 0.8)
            or summary_type == "Section-Wise Summary"
            or len(grouped_sections) > 3
        )

        section_summaries: List[SectionSummary] = []
        used_fallback = False
        fallback_notes: List[str] = []

        if needs_hierarchical:
            total_sec = max(1, len(grouped_sections))
            for idx, sec in enumerate(grouped_sections):
                pct = 0.15 + 0.50 * ((idx + 1) / total_sec)
                _report(pct, f"Summarizing section {idx + 1}/{total_sec}: {sec['heading']}...")
                sec_text = sec["text"][: min(len(sec["text"]), max(2200, spec.max_context_chars // 2))]

                def _sec_fallback(text=sec_text, heading=sec["heading"]) -> str:
                    return self._extractive_snippet(text, max_sentences=3) or f"Content from {heading}."

                sec_prompt = SECTION_SUMMARY_PROMPT.format(
                    paper_title=document.title,
                    section_heading=sec["heading"],
                    page_range=sec["page_range"],
                    section_text=sec_text,
                )
                sec_res = self.llm_service.generate(
                    sec_prompt,
                    model_name=model_name,
                    temperature=0.2,
                    max_new_tokens=320,
                    fallback_fn=_sec_fallback,
                )
                if sec_res.used_fallback:
                    used_fallback = True
                    if sec_res.fallback_reason and sec_res.fallback_reason not in fallback_notes:
                        fallback_notes.append(sec_res.fallback_reason)

                section_summaries.append(
                    SectionSummary(
                        heading=sec["heading"],
                        page_range=sec["page_range"],
                        summary=sec_res.text.strip(),
                    )
                )

            condensed = "\n\n".join(
                f"## {s.heading} (Pages {s.page_range})\n{s.summary}" for s in section_summaries
            )
        else:
            condensed = "\n\n".join(
                f"[Page {p.page_number} | {p.section_heading or 'Body'}]\n{p.text}"
                for p in pages
            )
            section_summaries = [
                SectionSummary(
                    heading=sec["heading"],
                    page_range=sec["page_range"],
                    summary=self._extractive_snippet(sec["text"], max_sentences=3),
                )
                for sec in grouped_sections
            ]

        condensed_trimmed = condensed[: max(2500, int(spec.max_context_chars * 0.85))]
        _report(0.75, f"Synthesizing structured {summary_type}...")

        style_inst = STYLE_INSTRUCTIONS.get(summary_type, STYLE_INSTRUCTIONS["Detailed Summary"])
        final_prompt = FINAL_SUMMARY_PROMPT.format(
            paper_title=document.title,
            summary_type=summary_type,
            style_instructions=style_inst,
            condensed_content=condensed_trimmed,
        )

        extractive_struct = self._build_extractive_structured_summary(
            document=document,
            pages=pages,
            summary_type=summary_type,
            section_summaries=section_summaries,
        )

        final_res = self.llm_service.generate(
            final_prompt,
            model_name=model_name,
            temperature=0.2,
            max_new_tokens=1100,
            fallback_fn=lambda: json.dumps(extractive_struct.model_dump(), ensure_ascii=False),
        )

        if final_res.used_fallback:
            used_fallback = True
            if final_res.fallback_reason and final_res.fallback_reason not in fallback_notes:
                fallback_notes.append(final_res.fallback_reason)

        parsed = self.llm_service.parse_json_response(final_res.text)
        if parsed:
            summary_obj = self._merge_parsed_summary(
                document=document,
                pages=pages,
                summary_type=summary_type,
                parsed=parsed,
                section_summaries=section_summaries,
                used_fallback=used_fallback,
                fallback_note=" ".join(fallback_notes),
            )
        else:
            # Keep LLM narrative inside executive_overview while preserving structured extraction
            summary_obj = extractive_struct.model_copy(
                update={
                    "executive_overview": final_res.text.strip()[:2500] or extractive_struct.executive_overview,
                    "used_fallback": used_fallback,
                    "fallback_note": " ".join(fallback_notes),
                }
            )

        markdown = self.render_markdown(summary_obj)

        if save_to_db:
            _report(0.92, "Saving summary to database...")
            self.repository.save_summary(
                document_id=document.id,
                paper_title=document.title,
                summary_type=summary_type,
                model_name=final_res.model_name,
                is_grounded=True,
                structured_data=summary_obj.model_dump(),
                rendered_markdown=markdown,
                processing_time_sec=time.perf_counter() - start,
            )

        _report(1.0, "Summary ready.")
        return summary_obj, markdown

    # ------------------------------------------------------------------
    # Section Grouping & Deterministic Extractive Grounding Helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _group_pages_by_section(
        document: Document, pages: List[DocumentPage]
    ) -> List[Dict[str, Any]]:
        groups: List[Dict[str, Any]] = []
        for page in pages:
            heading = (page.section_heading or "").strip() or f"Page {page.page_number}"
            if groups and groups[-1]["heading"] == heading and len(groups[-1]["text"]) < 5500:
                groups[-1]["pages"].append(page.page_number)
                groups[-1]["text"] += f"\n\n[Page {page.page_number}]\n{page.text}"
            else:
                groups.append(
                    {
                        "heading": heading,
                        "pages": [page.page_number],
                        "text": f"[Page {page.page_number}]\n{page.text}",
                    }
                )

        # Cap to at most 8 logical sections for speed on very long theses/books
        if len(groups) > 8:
            merged: List[Dict[str, Any]] = []
            step = max(1, (len(groups) + 7) // 8)
            for i in range(0, len(groups), step):
                chunk = groups[i : i + step]
                all_p = [p for g in chunk for p in g["pages"]]
                headings = " / ".join(dict.fromkeys(g["heading"] for g in chunk))[:90]
                merged.append(
                    {
                        "heading": headings,
                        "pages": all_p,
                        "text": "\n\n".join(g["text"] for g in chunk),
                    }
                )
            groups = merged

        for g in groups:
            p_list = g["pages"]
            g["page_range"] = f"{p_list[0]}" if p_list[0] == p_list[-1] else f"{p_list[0]}-{p_list[-1]}"
        return groups

    @staticmethod
    def _split_sentences(text: str) -> List[str]:
        cleaned = re.sub(r"\s+", " ", text or "").strip()
        if not cleaned:
            return []
        return [s.strip() for s in re.split(r"(?<=[.!?])\s+", cleaned) if len(s.strip()) > 25]

    @classmethod
    def _extractive_snippet(cls, text: str, max_sentences: int = 3) -> str:
        sents = cls._split_sentences(text)
        return " ".join(sents[:max_sentences])

    @classmethod
    def _find_sentences_by_keywords(
        cls, pages: List[DocumentPage], keywords: Tuple[str, ...], max_hits: int = 3
    ) -> List[str]:
        hits: List[str] = []
        for page in pages:
            for sent in cls._split_sentences(page.text):
                low = sent.lower()
                if any(kw in low for kw in keywords):
                    tagged = f"{sent} (p. {page.page_number})"
                    if tagged not in hits:
                        hits.append(tagged)
                    if len(hits) >= max_hits:
                        return hits
        return hits

    @classmethod
    def _build_extractive_structured_summary(
        cls,
        *,
        document: Document,
        pages: List[DocumentPage],
        summary_type: str,
        section_summaries: List[SectionSummary],
    ) -> StructuredSummary:
        """Purely document-grounded extractive summary (never invents facts)."""
        overview = document.abstract or cls._extractive_snippet(pages[0].text if pages else "", 4)
        problem = " ".join(
            cls._find_sentences_by_keywords(
                pages, ("problem", "challenge", "however", "bottleneck", "limitation of existing", "struggle"), 2
            )
        )
        objectives = " ".join(
            cls._find_sentences_by_keywords(
                pages, ("we propose", "this paper", "our goal", "objective", "we introduce", "we present"), 2
            )
        )
        contributions = cls._find_sentences_by_keywords(
            pages, ("contribution", "we propose", "we introduce", "novel", "first to"), 3
        )
        methodology = " ".join(
            cls._find_sentences_by_keywords(
                pages, ("method", "architecture", "algorithm", "framework", "pipeline", "trained"), 3
            )
        )
        datasets = " ".join(
            cls._find_sentences_by_keywords(
                pages, ("dataset", "benchmark", "corpus", "imagenet", "wmt", "squad", "mnist", "cifar", "evaluated on"), 2
            )
        )
        setup = " ".join(
            cls._find_sentences_by_keywords(
                pages, ("experiment", "hyperparameter", "learning rate", "batch size", "gpu", "optimizer", "epochs"), 2
            )
        )
        metrics_raw = cls._find_sentences_by_keywords(
            pages, ("accuracy", "f1", "bleu", "rouge", "precision", "recall", "auc", "mse", "rmse", "perplexity"), 3
        )
        results = " ".join(
            cls._find_sentences_by_keywords(
                pages, ("achieve", "outperform", "result", "state-of-the-art", "score", "improvement", "%"), 3
            )
        )
        limitations = cls._find_sentences_by_keywords(
            pages, ("limitation", "drawback", "threat", "weakness", "fail", "struggle", "computational cost"), 3
        )
        future_work = cls._find_sentences_by_keywords(
            pages, ("future work", "future research", "next step", "extend", "promising direction"), 3
        )
        significance = " ".join(
            cls._find_sentences_by_keywords(
                pages, ("conclu", "impact", "significant", "demonstrate", "practical", "pave the way"), 2
            )
        )

        # Detect explicitly named algorithms/models
        full_text = "\n".join(p.text for p in pages)
        model_patterns = re.findall(
            r"\b(?:Transformer|BERT|GPT-[234]|RoBERTa|ResNet(?:-\d+)?|VGG(?:-\d+)?|YOLO(?:v\d+)?|"
            r"LSTM|GRU|CNN|GNN|SVM|Random Forest|XGBoost|FAISS|BM25|AdamW?|SGD|CLIP|ViT|U-Net|Llama|Mistral|T5)\b",
            full_text,
        )
        algorithms = list(dict.fromkeys(model_patterns))[:10]

        metric_tokens = re.findall(
            r"\b(?:Accuracy|F1(?:-score)?|BLEU(?:-\d+)?|ROUGE(?:-[12L])?|Precision|Recall|AUC(?:-ROC)?|"
            r"mAP|IoU|MSE|RMSE|MAE|Perplexity|Latency|Throughput)\b",
            full_text,
            re.IGNORECASE,
        )
        seen_metrics: set = set()
        eval_metrics: List[str] = []
        for m in metric_tokens:
            norm = m.lower()
            if norm not in seen_metrics:
                seen_metrics.add(norm)
                eval_metrics.append(m.upper() if len(m) <= 4 else m.capitalize() if m.islower() else m)
        eval_metrics = eval_metrics[:10]
        if not eval_metrics and metrics_raw:
            eval_metrics = metrics_raw[:3]

        return StructuredSummary(
            paper_title=document.title,
            summary_type=summary_type,
            executive_overview=overview or "Not explicitly stated in the provided text.",
            research_problem=problem or "Not explicitly stated in the provided text.",
            research_objectives=objectives or "Not explicitly stated in the provided text.",
            main_contributions=contributions,
            research_methodology=methodology or "Not explicitly stated in the provided text.",
            algorithms_and_models=algorithms,
            dataset_information=datasets or "Not explicitly stated in the provided text.",
            experimental_setup=setup or "Not explicitly stated in the provided text.",
            evaluation_metrics=eval_metrics,
            important_results=results or "Not explicitly stated in the provided text.",
            limitations=limitations,
            future_research_directions=future_work,
            overall_significance=significance or "Not explicitly stated in the provided text.",
            section_summaries=section_summaries,
            supporting_pages=[p.page_number for p in pages],
        )

    @staticmethod
    def _as_list(val: Any) -> List[str]:
        if isinstance(val, list):
            return [str(x).strip() for x in val if str(x).strip()]
        if isinstance(val, str) and val.strip():
            return [val.strip()]
        return []

    @classmethod
    def _merge_parsed_summary(
        cls,
        *,
        document: Document,
        pages: List[DocumentPage],
        summary_type: str,
        parsed: Dict[str, Any],
        section_summaries: List[SectionSummary],
        used_fallback: bool,
        fallback_note: str,
    ) -> StructuredSummary:
        def _s(key: str) -> str:
            val = parsed.get(key)
            if isinstance(val, list):
                return "; ".join(str(x) for x in val if x)
            text = str(val or "").strip()
            return text or "Not explicitly stated in the provided text."

        return StructuredSummary(
            paper_title=document.title,
            summary_type=summary_type,
            executive_overview=_s("executive_overview"),
            research_problem=_s("research_problem"),
            research_objectives=_s("research_objectives"),
            main_contributions=cls._as_list(parsed.get("main_contributions")),
            research_methodology=_s("research_methodology"),
            algorithms_and_models=cls._as_list(parsed.get("algorithms_and_models")),
            dataset_information=_s("dataset_information"),
            experimental_setup=_s("experimental_setup"),
            evaluation_metrics=cls._as_list(parsed.get("evaluation_metrics")),
            important_results=_s("important_results"),
            limitations=cls._as_list(parsed.get("limitations")),
            future_research_directions=cls._as_list(parsed.get("future_research_directions")),
            overall_significance=_s("overall_significance"),
            section_summaries=section_summaries,
            supporting_pages=[p.page_number for p in pages],
            used_fallback=used_fallback,
            fallback_note=fallback_note,
        )

    @staticmethod
    def render_markdown(summary: StructuredSummary) -> str:
        """Render a StructuredSummary into clean, editable academic Markdown."""
        lines: List[str] = [
            f"# {summary.paper_title}",
            f"**Summary Type:** {summary.summary_type}",
            "",
            "## Executive Overview",
            summary.executive_overview,
            "",
            "## 1. Research Problem",
            summary.research_problem,
            "",
            "## 2. Research Objectives",
            summary.research_objectives,
            "",
            "## 3. Main Contributions",
        ]
        if summary.main_contributions:
            lines.extend(f"- {item}" for item in summary.main_contributions)
        else:
            lines.append("- Not explicitly stated in the provided text.")

        lines.extend(
            [
                "",
                "## 4. Research Methodology",
                summary.research_methodology,
                "",
                "## 5. Algorithms and Models",
            ]
        )
        if summary.algorithms_and_models:
            lines.extend(f"- {item}" for item in summary.algorithms_and_models)
        else:
            lines.append("- Not explicitly stated in the provided text.")

        lines.extend(
            [
                "",
                "## 6. Dataset Information",
                summary.dataset_information,
                "",
                "## 7. Experimental Setup",
                summary.experimental_setup,
                "",
                "## 8. Evaluation Metrics",
            ]
        )
        if summary.evaluation_metrics:
            lines.extend(f"- {item}" for item in summary.evaluation_metrics)
        else:
            lines.append("- Not explicitly stated in the provided text.")

        lines.extend(
            [
                "",
                "## 9. Important Results",
                summary.important_results,
                "",
                "## 10. Limitations",
            ]
        )
        if summary.limitations:
            lines.extend(f"- {item}" for item in summary.limitations)
        else:
            lines.append("- Not explicitly stated in the provided text.")

        lines.extend(["", "## 11. Future Research Directions"])
        if summary.future_research_directions:
            lines.extend(f"- {item}" for item in summary.future_research_directions)
        else:
            lines.append("- Not explicitly stated in the provided text.")

        lines.extend(
            [
                "",
                "## 12. Overall Significance",
                summary.overall_significance,
            ]
        )

        if summary.section_summaries:
            lines.extend(["", "## Section-Wise Breakdown"])
            for sec in summary.section_summaries:
                pr = f" *(Pages {sec.page_range})*" if sec.page_range else ""
                lines.append(f"### {sec.heading}{pr}")
                lines.append(sec.summary)
                lines.append("")

        return "\n".join(lines).strip()
