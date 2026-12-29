"""Interactive AI Research Assistant with RAG grounding and transparent knowledge labeling."""

from __future__ import annotations

from typing import Dict, List, Optional, Sequence

from modules.rag_pipeline import RAGPipeline
from prompts.templates import ASSISTANT_PROMPT
from services.llm_service import LLMService
from services.schema_models import AssistantResponse, Citation

ASSISTANT_MODES: Dict[str, str] = {
    "Explain Technical Concept": (
        "Explain the technical concept clearly from intuition to formal mechanics. "
        "Connect it to the uploaded paper context when available, and include a concrete example."
    ),
    "Explain Research Methodology": (
        "Break down the research methodology step-by-step: problem formulation, inputs/outputs, "
        "algorithmic steps, training/inference workflow, and design rationale."
    ),
    "Simplify Complex Paragraph": (
        "Rewrite the complex academic paragraph in clear, plain English suitable for an undergraduate student "
        "without losing technical accuracy. Define any unavoidable jargon."
    ),
    "Generate Viva Questions": (
        "Generate 8 insightful thesis/paper defense (viva) questions ranging from foundational understanding "
        "to critical methodological scrutiny, along with concise model answer guidance for each."
    ),
    "Generate MCQs with Answers": (
        "Generate 6 rigorous multiple-choice questions (A-D) testing comprehension of the topic/paper, "
        "followed by an Answer Key with brief explanations."
    ),
    "Generate Presentation Outline": (
        "Create a slide-by-slide academic presentation outline (10-12 slides) with slide titles, "
        "concise bullet points, visual/chart suggestions, and speaker notes."
    ),
    "Generate Literature Review Draft": (
        "Draft a structured thematic literature review synthesizing the selected uploaded papers with inline "
        "citations [Filename, p. X], highlighting trends, contrasts, and open challenges."
    ),
    "Suggest Potential Research Topics": (
        "Propose 5 concrete, feasible research topics with problem motivation, proposed approach, "
        "and evaluation strategy grounded in the uploaded papers' limitations when provided."
    ),
    "Explain Mathematical Equation": (
        "Decompose the equation symbol by symbol, explain the intuition behind each term, "
        "describe boundary/edge behavior, and connect it to the paper's objective."
    ),
    "Explain Research Findings": (
        "Interpret the experimental results and findings clearly: what improved, by how much, "
        "what baselines were compared, and what caveats apply."
    ),
}


class ResearchAssistant:
    """Provides 10 interactive research assistant modes with optional document-grounded RAG."""

    def __init__(
        self,
        *,
        rag_pipeline: RAGPipeline,
        llm_service: LLMService,
    ) -> None:
        self.rag_pipeline = rag_pipeline
        self.llm_service = llm_service

    def assist(
        self,
        *,
        mode: str,
        user_input: str,
        document_ids: Optional[Sequence[int]] = None,
        model_name: str = "Zephyr-7B",
        top_k: int = 5,
    ) -> AssistantResponse:
        cleaned_input = (user_input or "").strip()
        if not cleaned_input:
            raise ValueError("Please enter a prompt, paragraph, equation, or topic.")

        mode_instruction = ASSISTANT_MODES.get(
            mode, "Provide a clear, rigorous academic explanation."
        )

        citations: List[Citation] = []
        grounded_context = "No uploaded paper was selected. Respond using general academic knowledge only."
        is_grounded = False

        if document_ids:
            # Use user_input + mode as retrieval query to pull relevant sections
            retrieval_query = f"{mode}: {cleaned_input}"
            retrieved = self.rag_pipeline.retrieve(
                retrieval_query,
                document_ids=document_ids,
                top_k=top_k,
                min_similarity=0.08,
            )
            if retrieved:
                citations = RAGPipeline._build_citations(retrieved)
                grounded_context = RAGPipeline._format_context(retrieved, max_chars=6500)
                is_grounded = True
            else:
                grounded_context = (
                    "Documents were selected, but no directly matching passages were retrieved. "
                    "Clearly inform the user that the selected papers did not contain matching excerpts."
                )

        prompt = ASSISTANT_PROMPT.format(
            mode=mode,
            mode_instruction=mode_instruction,
            grounded_context=grounded_context,
            user_input=cleaned_input,
        )

        def _fallback() -> str:
            return self._build_fallback_response(mode, cleaned_input, citations, is_grounded)

        res = self.llm_service.generate(
            prompt,
            model_name=model_name,
            temperature=0.35,
            max_new_tokens=1100,
            fallback_fn=_fallback,
        )

        doc_section, general_section = self._split_knowledge_sections(res.text, is_grounded)

        return AssistantResponse(
            mode=mode,
            query=cleaned_input,
            document_grounded_answer=doc_section,
            general_ai_explanation=general_section,
            citations=citations,
            is_document_grounded=is_grounded,
            model_name=res.model_name,
            used_fallback=res.used_fallback,
            fallback_note=res.fallback_reason,
        )

    @staticmethod
    def _split_knowledge_sections(text: str, is_grounded: bool):
        """Split model output into clearly labeled Document-Grounded vs General AI sections."""
        marker_doc = "### Document-Grounded Analysis"
        marker_gen = "### General AI Knowledge & Explanation"

        if marker_doc in text and marker_gen in text:
            _, rest = text.split(marker_doc, 1)
            doc_part, gen_part = rest.split(marker_gen, 1)
            return doc_part.strip(), gen_part.strip()

        if is_grounded:
            return text.strip(), ""
        return "", text.strip()

    @staticmethod
    def _build_fallback_response(
        mode: str, query: str, citations: List[Citation], is_grounded: bool
    ) -> str:
        parts: List[str] = []
        if is_grounded and citations:
            parts.append("### Document-Grounded Analysis")
            parts.append(
                f"Remote HuggingFace LLM is currently unavailable. Below are the most relevant "
                f"passages retrieved from your uploaded paper(s) for **{mode}**:\n"
            )
            for idx, c in enumerate(citations[:4], start=1):
                sec = f" ({c.section_heading})" if c.section_heading else ""
                parts.append(f"{idx}. **[{c.filename}, p. {c.page_number}{sec}]**: {c.excerpt}")
            parts.append("")
        parts.append("### General AI Knowledge & Explanation")
        parts.append(
            f"To generate full interactive **{mode}** synthesis for \"{query[:140]}\", "
            "configure `HUGGINGFACEHUB_API_TOKEN` in `.env` or the **Settings** page."
        )
        return "\n".join(parts)
