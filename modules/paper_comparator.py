"""Multi-paper research comparison engine separating extracted paper facts from AI interpretations."""

from __future__ import annotations

import json
from typing import Any, Callable, Dict, List, Optional, Sequence

from database.models import Document
from database.repository import ResearchRepository
from modules.information_extractor import InformationExtractor
from modules.summarizer import PaperSummarizer
from prompts.templates import COMPARISON_SYNTHESIS_PROMPT
from services.llm_service import LLMService
from services.schema_models import ComparisonDimension, ComparisonResult, PaperProfile


COMPARISON_DIMENSIONS = [
    ("research_problem", "Research Problem"),
    ("objectives", "Objectives"),
    ("methodology", "Methodology"),
    ("algorithms", "Algorithms"),
    ("models", "Models / Architectures"),
    ("datasets", "Datasets"),
    ("experimental_setup", "Experimental Setup"),
    ("evaluation_metrics", "Evaluation Metrics"),
    ("results", "Key Results"),
    ("contributions", "Main Contributions"),
    ("limitations", "Documented Limitations"),
    ("future_work", "Future Work"),
]


class PaperComparator:
    """Compares two or more uploaded research papers across 12 standardized dimensions."""

    def __init__(
        self,
        *,
        repository: ResearchRepository,
        llm_service: LLMService,
        extractor: Optional[InformationExtractor] = None,
    ) -> None:
        self.repository = repository
        self.llm_service = llm_service
        self.extractor = extractor or InformationExtractor(
            repository=repository, llm_service=llm_service
        )

    def compare(
        self,
        documents: Sequence[Document],
        *,
        model_name: str = "Zephyr-7B",
        save_to_db: bool = True,
        progress_callback: Optional[Callable[[float, str], None]] = None,
    ) -> ComparisonResult:
        if len(documents) < 2:
            raise ValueError("Select at least two uploaded research papers to compare.")

        def _report(pct: float, msg: str) -> None:
            if progress_callback:
                progress_callback(pct, msg)

        profiles: List[PaperProfile] = []
        used_fallback = False
        fallback_notes: List[str] = []

        # Step 1: Extract grounded profile for each paper individually
        for idx, doc in enumerate(documents):
            _report(
                0.10 + 0.45 * ((idx + 1) / len(documents)),
                f"Extracting facts from paper {idx + 1}/{len(documents)}: {doc.title[:50]}...",
            )
            profile = self._build_paper_profile(doc, model_name=model_name)
            profiles.append(profile)

        # Step 2: Build deterministic side-by-side comparison table from extracted facts
        table: List[ComparisonDimension] = []
        for field_key, label in COMPARISON_DIMENSIONS:
            row_vals = {p.paper_title: getattr(p, field_key) for p in profiles}
            table.append(ComparisonDimension(dimension=label, values_by_paper=row_vals))

        # Step 3: Synthesize AI-generated comparative interpretations
        _report(0.70, "Synthesizing similarities, differences, strengths, and insights...")
        profiles_json = json.dumps(
            [p.model_dump() for p in profiles], ensure_ascii=False, indent=2
        )
        spec = self.llm_service.get_model_spec(model_name)
        prompt = COMPARISON_SYNTHESIS_PROMPT.format(
            paper_profiles_json=profiles_json[: max(3000, int(spec.max_context_chars * 0.85))]
        )

        fallback_analysis = self._build_deterministic_synthesis(profiles)
        res = self.llm_service.generate(
            prompt,
            model_name=model_name,
            temperature=0.25,
            max_new_tokens=1100,
            fallback_fn=lambda: json.dumps(fallback_analysis, ensure_ascii=False),
        )
        if res.used_fallback:
            used_fallback = True
            if res.fallback_reason:
                fallback_notes.append(res.fallback_reason)

        parsed = self.llm_service.parse_json_response(res.text) or fallback_analysis

        result = ComparisonResult(
            paper_titles=[p.paper_title for p in profiles],
            extracted_profiles=profiles,
            comparison_table=table,
            similarities=self._as_str_list(parsed.get("similarities")) or fallback_analysis["similarities"],
            differences=self._as_str_list(parsed.get("differences")) or fallback_analysis["differences"],
            strengths_and_weaknesses=self._normalize_sw(
                parsed.get("strengths_and_weaknesses"), profiles, fallback_analysis["strengths_and_weaknesses"]
            ),
            methodological_comparison=str(
                parsed.get("methodological_comparison") or fallback_analysis["methodological_comparison"]
            ),
            research_insights=self._as_str_list(parsed.get("research_insights"))
            or fallback_analysis["research_insights"],
            model_name=res.model_name,
            used_fallback=used_fallback,
            fallback_note=" ".join(fallback_notes),
        )

        if save_to_db:
            _report(0.92, "Saving comparison report to database...")
            title = " vs ".join(d.title[:45] for d in documents[:3])
            if len(documents) > 3:
                title += f" (+{len(documents) - 3} more)"
            self.repository.save_comparison(
                title=title,
                document_ids=[d.id for d in documents],
                model_name=res.model_name,
                result_data=result.model_dump(),
            )

        _report(1.0, "Comparison complete.")
        return result

    def _build_paper_profile(self, document: Document, *, model_name: str) -> PaperProfile:
        """Build a PaperProfile reusing saved structured extraction/summary if available."""
        pages = self.repository.get_document_pages(document.id)
        ext = self.extractor._heuristic_extract(document, pages)
        ext_summary = PaperSummarizer._build_extractive_structured_summary(
            document=document,
            pages=pages,
            summary_type="Detailed Summary",
            section_summaries=[],
        )

        # If a previously saved LLM extraction exists, prefer its richer fields
        saved_extractions = self.repository.list_extracted_info(document_id=document.id, limit=1)
        if saved_extractions:
            try:
                saved_data = json.loads(saved_extractions[0].result_json)
                ext = InformationExtractor._merge_with_baseline(ext, saved_data, False, "")
            except Exception:
                pass

        return PaperProfile(
            document_id=document.id,
            paper_title=document.title,
            filename=document.filename,
            research_problem=ext_summary.research_problem,
            objectives="; ".join(ext.research_objectives) or ext_summary.research_objectives,
            methodology=ext.methodology if ext.methodology != "Not specified in document" else ext_summary.research_methodology,
            algorithms=", ".join(ext.algorithms) or "Not explicitly stated in document",
            models=", ".join(ext.model_architectures) or ", ".join(ext_summary.algorithms_and_models) or "Not explicitly stated in document",
            datasets=", ".join(ext.dataset_names) or ext_summary.dataset_information,
            experimental_setup=ext_summary.experimental_setup,
            evaluation_metrics=", ".join(ext.evaluation_metrics) or "Not explicitly stated in document",
            results="; ".join(ext.experimental_results[:3]) or ext_summary.important_results,
            contributions="; ".join(ext_summary.main_contributions[:3]) or "Not explicitly stated in document",
            limitations="; ".join(ext.limitations[:3]) or "; ".join(ext_summary.limitations[:3]) or "Not explicitly stated in document",
            future_work="; ".join(ext.future_work[:3]) or "; ".join(ext_summary.future_research_directions[:3]) or "Not explicitly stated in document",
            supporting_pages=[p.page_number for p in pages],
        )

    @staticmethod
    def _build_deterministic_synthesis(profiles: List[PaperProfile]) -> Dict[str, Any]:
        """Honest rule-based comparison synthesis when remote LLM is unavailable."""
        all_metrics = [set(m.strip().lower() for m in p.evaluation_metrics.split(",") if m.strip() and "not " not in m.lower()) for p in profiles]
        shared_metrics = set.intersection(*all_metrics) if all_metrics and all(all_metrics) else set()

        all_datasets = [set(d.strip().lower() for d in p.datasets.split(",") if d.strip() and "not " not in d.lower()) for p in profiles]
        shared_datasets = set.intersection(*all_datasets) if all_datasets and all(all_datasets) else set()

        similarities: List[str] = []
        if shared_metrics:
            similarities.append(f"Shared evaluation metrics detected across papers: {', '.join(sorted(shared_metrics))}.")
        if shared_datasets:
            similarities.append(f"Shared datasets/benchmarks referenced: {', '.join(sorted(shared_datasets))}.")
        if not similarities:
            similarities.append(
                f"All {len(profiles)} papers follow an empirical evaluation structure reporting methodology and results."
            )

        differences = [
            f"'{p.paper_title}' utilizes models/architectures ({p.models[:120]}) and datasets ({p.datasets[:120]})."
            for p in profiles
        ]

        sw: Dict[str, Dict[str, List[str]]] = {}
        for p in profiles:
            sw[p.paper_title] = {
                "strengths": [
                    f"Documented contributions: {p.contributions[:180]}",
                    f"Reported results: {p.results[:180]}",
                ],
                "weaknesses": [
                    f"Documented limitations: {p.limitations[:200]}",
                ],
            }

        method_comp = " ".join(
            f"{p.paper_title} adopts {p.methodology[:220]}." for p in profiles
        )

        insights = [
            "Cross-check shared metrics and datasets carefully before directly ranking numeric results across papers.",
            "Compare documented limitations across the selected papers to identify complementary strengths.",
        ]

        return {
            "similarities": similarities,
            "differences": differences,
            "strengths_and_weaknesses": sw,
            "methodological_comparison": method_comp,
            "research_insights": insights,
        }

    @staticmethod
    def _as_str_list(val: Any) -> List[str]:
        if isinstance(val, list):
            return [str(x).strip() for x in val if str(x).strip()]
        if isinstance(val, str) and val.strip():
            return [val.strip()]
        return []

    @classmethod
    def _normalize_sw(
        cls,
        raw: Any,
        profiles: List[PaperProfile],
        fallback: Dict[str, Dict[str, List[str]]],
    ) -> Dict[str, Dict[str, List[str]]]:
        if not isinstance(raw, dict) or not raw:
            return fallback
        cleaned: Dict[str, Dict[str, List[str]]] = {}
        for title, block in raw.items():
            if isinstance(block, dict):
                cleaned[str(title)] = {
                    "strengths": cls._as_str_list(block.get("strengths")),
                    "weaknesses": cls._as_str_list(block.get("weaknesses")),
                }
        return cleaned or fallback
