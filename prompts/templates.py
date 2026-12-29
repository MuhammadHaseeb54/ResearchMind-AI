"""Prompt templates using modern langchain_core.prompts.PromptTemplate."""

from __future__ import annotations

try:
    from langchain_core.prompts import PromptTemplate
except ImportError:  # pragma: no cover - fallback before langchain_core is installed
    class PromptTemplate:  # type: ignore[no-redef]
        def __init__(self, input_variables, template):
            self.input_variables = input_variables
            self.template = template

        def format(self, **kwargs) -> str:
            return self.template.format(**kwargs)


# ---------------------------------------------------------------------------
# 1. Preserved Legacy Title Summarizer Prompt (from original paper_sumerizer.py)
# ---------------------------------------------------------------------------
LEGACY_TITLE_SUMMARY_PROMPT = PromptTemplate(
    input_variables=["paper_title", "style"],
    template=(
        "You are an expert academic research assistant.\n"
        "Summarize the well-known research paper titled: {paper_title}\n\n"
        "Requested Style: {style}\n\n"
        "IMPORTANT: Because no PDF text was supplied in Quick Title Mode, clearly note if you are "
        "unsure about exact figures and never fabricate experimental numbers.\n\n"
        "Provide a clear, well-structured Markdown summary covering:\n"
        "### 1. Main Contribution\n"
        "### 2. Key Methodology\n"
        "### 3. Important Results\n"
        "### 4. Significance\n"
    ),
)

# ---------------------------------------------------------------------------
# 2. Hierarchical Document Summarization Prompts
# ---------------------------------------------------------------------------
SECTION_SUMMARY_PROMPT = PromptTemplate(
    input_variables=["paper_title", "section_heading", "page_range", "section_text"],
    template=(
        "You are an expert scientific analyst. Summarize the following section from the research paper "
        "\"{paper_title}\".\n"
        "Section: {section_heading} (Pages: {page_range})\n\n"
        "STRICT RULES:\n"
        "- Only state facts explicitly supported by the text below.\n"
        "- Preserve exact dataset names, model names, metrics, and limitations if mentioned.\n"
        "- Keep it concise (4-7 sentences or concise bullet points).\n\n"
        "SECTION TEXT:\n{section_text}\n\n"
        "CONCISE GROUNDED SECTION SUMMARY:"
    ),
)

FINAL_SUMMARY_PROMPT = PromptTemplate(
    input_variables=["paper_title", "summary_type", "style_instructions", "condensed_content"],
    template=(
        "You are ResearchMind AI, a rigorous academic paper analysis engine.\n"
        "Analyze the extracted content of the research paper \"{paper_title}\" and generate a "
        "{summary_type}.\n\n"
        "STYLE GUIDANCE: {style_instructions}\n\n"
        "STRICT GROUNDING RULES:\n"
        "- Base EVERY statement strictly on the provided paper content.\n"
        "- NEVER invent metrics, datasets, citations, or claims not present in the text.\n"
        "- If a field is not mentioned in the document, write \"Not explicitly stated in the provided text.\" "
        "or leave the list empty.\n\n"
        "Return ONLY valid JSON matching this exact schema (no markdown fences, no extra prose):\n"
        "{{\n"
        '  "executive_overview": "string",\n'
        '  "research_problem": "string",\n'
        '  "research_objectives": "string",\n'
        '  "main_contributions": ["string"],\n'
        '  "research_methodology": "string",\n'
        '  "algorithms_and_models": ["string"],\n'
        '  "dataset_information": "string",\n'
        '  "experimental_setup": "string",\n'
        '  "evaluation_metrics": ["string"],\n'
        '  "important_results": "string",\n'
        '  "limitations": ["string"],\n'
        '  "future_research_directions": ["string"],\n'
        '  "overall_significance": "string"\n'
        "}}\n\n"
        "PAPER CONTENT:\n{condensed_content}\n"
    ),
)

# ---------------------------------------------------------------------------
# 3. Grounded RAG QA Prompt
# ---------------------------------------------------------------------------
RAG_QA_PROMPT = PromptTemplate(
    input_variables=["context", "chat_history", "question"],
    template=(
        "You are ResearchMind AI answering a user's question strictly from uploaded research paper excerpts.\n\n"
        "MANDATORY CITATION & FAITHFULNESS RULES:\n"
        "1. Answer ONLY using facts present in the RETRIEVED CONTEXT below.\n"
        "2. Cite supporting sources inline using [DocumentFilename, p. X] matching the exact page numbers "
        "given in the context headers.\n"
        "3. NEVER fabricate citations, page numbers, results, or quotes.\n"
        "4. If the retrieved context does not contain enough information to answer the question, explicitly "
        "state: \"The provided documents do not contain sufficient information to answer this question.\" "
        "and mention what related details (if any) were found.\n\n"
        "CONVERSATION HISTORY:\n{chat_history}\n\n"
        "RETRIEVED CONTEXT:\n{context}\n\n"
        "USER QUESTION: {question}\n\n"
        "GROUNDED ANSWER WITH PAGE CITATIONS:"
    ),
)

# ---------------------------------------------------------------------------
# 4. Structured Information Extraction Prompt
# ---------------------------------------------------------------------------
INFORMATION_EXTRACTION_PROMPT = PromptTemplate(
    input_variables=["paper_title", "document_text"],
    template=(
        "You are an academic information extraction system. Extract structured metadata and experimental "
        "details from the research paper text below.\n\n"
        "STRICT RULES:\n"
        "- Extract ONLY facts explicitly stated in the text.\n"
        "- Do NOT guess missing authors, years, dataset sizes, or results.\n"
        "- Use \"Not specified in document\" for missing string fields, [] for missing lists, {{}} for missing maps.\n\n"
        "Return ONLY valid JSON matching this schema:\n"
        "{{\n"
        '  "paper_title": "string",\n'
        '  "authors": ["string"],\n'
        '  "publication_year": "string",\n'
        '  "abstract": "string",\n'
        '  "keywords": ["string"],\n'
        '  "research_objectives": ["string"],\n'
        '  "methodology": "string",\n'
        '  "dataset_names": ["string"],\n'
        '  "dataset_sizes": {{"dataset_name": "size description"}},\n'
        '  "algorithms": ["string"],\n'
        '  "model_architectures": ["string"],\n'
        '  "evaluation_metrics": ["string"],\n'
        '  "experimental_results": ["string"],\n'
        '  "limitations": ["string"],\n'
        '  "future_work": ["string"],\n'
        '  "references": ["string"]\n'
        "}}\n\n"
        "DOCUMENT TITLE HINT: {paper_title}\n"
        "DOCUMENT EXCERPTS:\n{document_text}\n"
    ),
)

# ---------------------------------------------------------------------------
# 5. Multi-Paper Comparison Prompt
# ---------------------------------------------------------------------------
COMPARISON_SYNTHESIS_PROMPT = PromptTemplate(
    input_variables=["paper_profiles_json"],
    template=(
        "You are a senior research synthesis expert comparing multiple uploaded research papers.\n"
        "You are given structured facts extracted from each paper below.\n\n"
        "STRICT RULES:\n"
        "- Do NOT distort or invent facts about any paper.\n"
        "- Clearly base similarities, differences, strengths/weaknesses, and insights on the supplied profiles.\n"
        "- Return ONLY valid JSON matching this schema:\n"
        "{{\n"
        '  "similarities": ["string"],\n'
        '  "differences": ["string"],\n'
        '  "strengths_and_weaknesses": {{\n'
        '    "Paper Title": {{"strengths": ["string"], "weaknesses": ["string"]}}\n'
        "  }},\n"
        '  "methodological_comparison": "string",\n'
        '  "research_insights": ["string"]\n'
        "}}\n\n"
        "EXTRACTED PAPER PROFILES:\n{paper_profiles_json}\n"
    ),
)

# ---------------------------------------------------------------------------
# 6. Research Gap Analysis Prompt
# ---------------------------------------------------------------------------
GAP_ANALYSIS_PROMPT = PromptTemplate(
    input_variables=["papers_evidence"],
    template=(
        "You are an academic research gap analyst reviewing a supplied collection of uploaded papers.\n\n"
        "CRITICAL EPISTEMIC RULES:\n"
        "- NEVER claim that a topic is unexplored across the entire academic field based only on these papers.\n"
        "- Clearly separate (1) recurring limitations documented in the supplied papers, (2) methodological "
        "divergences and underexplored areas WITHIN THIS COLLECTION, and (3) AI-generated potential research "
        "directions and questions.\n"
        "- Cite the paper title and page number when referencing documented limitations.\n\n"
        "Return ONLY valid JSON matching this schema:\n"
        "{{\n"
        '  "recurring_limitations": ["string"],\n'
        '  "methodological_divergences": ["string"],\n'
        '  "underexplored_areas_in_collection": ["string"],\n'
        '  "suggested_research_directions": ["string"],\n'
        '  "potential_research_questions": ["string"]\n'
        "}}\n\n"
        "DOCUMENTED LIMITATIONS, FUTURE WORK, AND METHODOLOGY EVIDENCE:\n{papers_evidence}\n"
    ),
)

# ---------------------------------------------------------------------------
# 7. AI Research Assistant Prompt
# ---------------------------------------------------------------------------
ASSISTANT_PROMPT = PromptTemplate(
    input_variables=["mode", "mode_instruction", "grounded_context", "user_input"],
    template=(
        "You are ResearchMind AI, an interactive academic research assistant.\n"
        "Selected Assistant Mode: {mode}\n"
        "Mode Instructions: {mode_instruction}\n\n"
        "TRANSPARENCY REQUIREMENT:\n"
        "- If DOCUMENT CONTEXT is provided below, answer strictly from it in a section titled "
        "'### Document-Grounded Analysis' with [Filename, p. X] citations.\n"
        "- Put any broader conceptual explanation, background knowledge, or pedagogical examples in a clearly "
        "labeled section titled '### General AI Knowledge & Explanation'.\n"
        "- Never present general knowledge as if it were extracted from the uploaded paper.\n\n"
        "DOCUMENT CONTEXT:\n{grounded_context}\n\n"
        "USER REQUEST:\n{user_input}\n"
    ),
)
