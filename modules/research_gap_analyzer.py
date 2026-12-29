"""Research gap analysis module — strictly distinguishes documented limitations, collection patterns, and AI ideas."""

from __future__ import annotations

import json
import re
from typing import Any, Callable, Dict, List, Optional, Sequence

from database.models import Document, DocumentPage
from database.repository import ResearchRepository
from prompts.templates import GAP_ANALYSIS_PROMPT
from services.llm_service import LLMService
from services.schema_models import DocumentedLimitation, GapAnalysisReport

_LIMITATION_PATTERNS = (
    "limitation",
    "drawback",
    "weakness",
    "threat to validity",
    "threats to validity",
    "constraint",
    "bottleneck",
    "fail to",
    "struggles to",
    "struggle with",
    "computational cost",
    "limited to",
    "shortcoming",
    "caveat",
    "does not generalize",
    "cannot handle",
)

_FUTURE_WORK_PATTERNS = (
    "future work",
    "future research",
    "future direction",
    "in the future",
    "plan to extend",
    "promising direction",
    "open question",
    "remains open",
    "we leave",
    "further investigation",
    "next step",
)


class ResearchGapAnalyzer:
    """Identifies documented limitations, recurring patterns, and AI-proposed research opportunities."""

    def __init__(
        self,
        *,
        repository: ResearchRepository,
        llm_service: LLMService,
    ) -> None:
        self.repository = repository
        self.llm_service = llm_service

    def analyze(
        self,
        documents: Sequence[Document],
        *,
        model_name: str = "Zephyr-7B",
        save_to_db: bool = True,
        progress_callback: Optional[Callable[[float, str], None]] = None,
    ) -> GapAnalysisReport:
        if not documents:
            raise ValueError("Select at least one uploaded research paper for gap analysis.")

        def _report(pct: float, msg: str) -> None:
            if progress_callback:
                progress_callback(pct, msg)

        explicit_limitations: List[DocumentedLimitation] = []
        explicit_future_work: List[DocumentedLimitation] = []
        evidence_blocks: List[str] = []

        for idx, doc in enumerate(documents):
            _report(
                0.10 + 0.45 * ((idx + 1) / len(documents)),
                f"Extracting documented limitations & future work from '{doc.title[:45]}'...",
            )
            pages = self.repository.get_document_pages(doc.id)
            doc_lims = self._extract_statements(doc, pages, _LIMITATION_PATTERNS, "limitation")
            doc_fut = self._extract_statements(doc, pages, _FUTURE_WORK_PATTERNS, "future_work")
            explicit_limitations.extend(doc_lims)
            explicit_future_work.extend(doc_fut)

            lim_lines = [
                f"  - [p. {', '.join(map(str, item.page_numbers))}] {item.statement}"
                for item in doc_lims[:6]
            ] or ["  - No explicit limitation sentence detected."]
            fut_lines = [
                f"  - [p. {', '.join(map(str, item.page_numbers))}] {item.statement}"
                for item in doc_fut[:6]
            ] or ["  - No explicit future-work sentence detected."]

            evidence_blocks.append(
                f"PAPER: {doc.title} ({doc.filename})\n"
                f"Documented Limitations:\n" + "\n".join(lim_lines) + "\n"
                f"Documented Future Work:\n" + "\n".join(fut_lines)
            )

        _report(0.70, "Synthesizing recurring patterns and potential research opportunities...")
        spec = self.llm_service.get_model_spec(model_name)
        evidence_text = "\n\n---\n\n".join(evidence_blocks)[: max(3000, int(spec.max_context_chars * 0.85))]
        prompt = GAP_ANALYSIS_PROMPT.format(papers_evidence=evidence_text)

        fallback_data = self._build_deterministic_gap_synthesis(
            documents, explicit_limitations, explicit_future_work
        )
        res = self.llm_service.generate(
            prompt,
            model_name=model_name,
            temperature=0.3,
            max_new_tokens=1000,
            fallback_fn=lambda: json.dumps(fallback_data, ensure_ascii=False),
        )
        parsed = self.llm_service.parse_json_response(res.text) or fallback_data

        report = GapAnalysisReport(
            analyzed_papers=[d.title for d in documents],
            explicit_limitations=explicit_limitations,
            explicit_future_work=explicit_future_work,
            recurring_limitations=self._as_list(parsed.get("recurring_limitations"))
            or fallback_data["recurring_limitations"],
            methodological_divergences=self._as_list(parsed.get("methodological_divergences"))
            or fallback_data["methodological_divergences"],
            underexplored_areas_in_collection=self._as_list(
                parsed.get("underexplored_areas_in_collection")
            )
            or fallback_data["underexplored_areas_in_collection"],
            suggested_research_directions=self._as_list(parsed.get("suggested_research_directions"))
            or fallback_data["suggested_research_directions"],
            potential_research_questions=self._as_list(parsed.get("potential_research_questions"))
            or fallback_data["potential_research_questions"],
            model_name=res.model_name,
            used_fallback=res.used_fallback,
            fallback_note=res.fallback_reason,
        )

        if save_to_db:
            _report(0.92, "Saving gap analysis report...")
            title = (
                f"Gap Analysis: {documents[0].title[:60]}"
                if len(documents) == 1
                else f"Gap Analysis across {len(documents)} papers"
            )
            self.repository.save_gap_analysis(
                title=title,
                document_ids=[d.id for d in documents],
                model_name=res.model_name,
                result_data=report.model_dump(),
            )

        _report(1.0, "Gap analysis complete.")
        return report

    @staticmethod
    def _extract_statements(
        doc: Document,
        pages: List[DocumentPage],
        patterns: tuple,
        category: str,
        max_items: int = 8,
    ) -> List[DocumentedLimitation]:
        results: List[DocumentedLimitation] = []
        seen_normalized: set = set()

        for page in pages:
            in_target_section = any(
                k in (page.section_heading or "").lower()
                for k in ("limitation", "future", "discussion", "conclusion", "threat")
            )
            cleaned = re.sub(r"\s+", " ", page.text or "")
            for sent in re.split(r"(?<=[.!?])\s+", cleaned):
                s = sent.strip()
                if len(s) < 30 or len(s) > 450:
                    continue
                low = s.lower()
                matched = any(p in low for p in patterns)
                if matched or (in_target_section and category == "limitation" and "however" in low):
                    norm = low[:80]
                    if norm not in seen_normalized:
                        seen_normalized.add(norm)
                        results.append(
                            DocumentedLimitation(
                                paper_title=doc.title,
                                document_id=doc.id,
                                page_numbers=[page.page_number],
                                statement=s,
                                category=category,
                            )
                        )
                    if len(results) >= max_items:
                        return results
        return results

    @staticmethod
    def _build_deterministic_gap_synthesis(
        documents: Sequence[Document],
        explicit_limitations: List[DocumentedLimitation],
        explicit_future_work: List[DocumentedLimitation],
    ) -> Dict[str, List[str]]:
        themes = {
            "computational cost / scalability": ("computational", "memory", "latency", "cost", "scalab", "runtime", "gpu"),
            "generalization / domain transfer": ("generaliz", "domain", "out-of-distribution", "unseen", "cross-domain"),
            "dataset size / quality / bias": ("dataset", "data", "annotation", "label", "bias", "small sample"),
            "interpretability / robustness": ("interpret", "explain", "robust", "noise", "hallucinat", "error"),
        }

        recurring: List[str] = []
        for theme_name, kws in themes.items():
            matched_papers = sorted(
                {
                    item.paper_title
                    for item in explicit_limitations
                    if any(kw in item.statement.lower() for kw in kws)
                }
            )
            if matched_papers:
                recurring.append(
                    f"Theme '{theme_name}' appears in {len(matched_papers)} paper(s): {', '.join(matched_papers)}."
                )

        if not recurring:
            recurring = [
                f"Extracted {len(explicit_limitations)} explicit limitation statement(s) across {len(documents)} paper(s)."
            ]

        divergences = [
            f"Review methodology differences across {', '.join(d.title[:40] for d in documents[:4])} to determine whether limitations stem from architecture choice or evaluation protocol."
        ]

        underexplored = [
            "Within this uploaded collection, standardized cross-paper benchmarking under identical compute budgets and datasets appears limited."
        ]

        directions: List[str] = []
        for fw in explicit_future_work[:4]:
            pages_str = ", ".join(map(str, fw.page_numbers))
            directions.append(
                f"Build on future work noted in '{fw.paper_title}' (p. {pages_str}): {fw.statement[:200]}"
            )
        if not directions:
            directions.append(
                "Evaluate the methods in the uploaded collection on larger, more diverse out-of-domain datasets with unified error analysis."
            )

        questions = [
            f"How can the primary limitations documented in '{documents[0].title[:60]}' be mitigated without sacrificing reported evaluation performance?",
            "To what extent do the methods across this uploaded collection generalize across unseen domains and constrained compute budgets?",
            "Can hybridizing the complementary techniques from the uploaded papers resolve their individual documented bottlenecks?",
        ]

        return {
            "recurring_limitations": recurring,
            "methodological_divergences": divergences,
            "underexplored_areas_in_collection": underexplored,
            "suggested_research_directions": directions,
            "potential_research_questions": questions,
        }

    @staticmethod
    def _as_list(val: Any) -> List[str]:
        if isinstance(val, list):
            return [str(x).strip() for x in val if str(x).strip()]
        if isinstance(val, str) and val.strip():
            return [val.strip()]
        return []
