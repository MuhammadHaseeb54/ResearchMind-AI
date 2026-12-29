"""Pydantic v2 structured schemas for all ResearchMind AI outputs."""

from __future__ import annotations

from typing import Dict, List, Optional

from pydantic import BaseModel, Field


class Citation(BaseModel):
    """Page-level verifiable source citation."""

    document_id: int
    filename: str
    paper_title: str = ""
    page_number: int
    section_heading: str = ""
    excerpt: str = ""
    score: float = 0.0


class SectionSummary(BaseModel):
    """Summary of an individual section in a research paper."""

    heading: str
    page_range: str = ""
    summary: str


class StructuredSummary(BaseModel):
    """Structured analysis covering all 12 core research paper dimensions."""

    paper_title: str
    summary_type: str
    executive_overview: str = ""
    research_problem: str = "Not explicitly stated in the provided text."
    research_objectives: str = "Not explicitly stated in the provided text."
    main_contributions: List[str] = Field(default_factory=list)
    research_methodology: str = "Not explicitly stated in the provided text."
    algorithms_and_models: List[str] = Field(default_factory=list)
    dataset_information: str = "Not explicitly stated in the provided text."
    experimental_setup: str = "Not explicitly stated in the provided text."
    evaluation_metrics: List[str] = Field(default_factory=list)
    important_results: str = "Not explicitly stated in the provided text."
    limitations: List[str] = Field(default_factory=list)
    future_research_directions: List[str] = Field(default_factory=list)
    overall_significance: str = "Not explicitly stated in the provided text."
    section_summaries: List[SectionSummary] = Field(default_factory=list)
    supporting_pages: List[int] = Field(default_factory=list)
    used_fallback: bool = False
    fallback_note: str = ""


class RAGAnswer(BaseModel):
    """Grounded RAG response with explicit citations and sufficiency status."""

    question: str
    answer: str
    citations: List[Citation] = Field(default_factory=list)
    sufficient_context: bool = True
    model_name: str = ""
    used_fallback: bool = False
    fallback_note: str = ""


class ExtractedPaperInfo(BaseModel):
    """Dedicated structured extraction output — never invents missing values."""

    paper_title: str = "Not specified in document"
    authors: List[str] = Field(default_factory=list)
    publication_year: str = "Not specified in document"
    abstract: str = "Not specified in document"
    keywords: List[str] = Field(default_factory=list)
    research_objectives: List[str] = Field(default_factory=list)
    methodology: str = "Not specified in document"
    dataset_names: List[str] = Field(default_factory=list)
    dataset_sizes: Dict[str, str] = Field(default_factory=dict)
    algorithms: List[str] = Field(default_factory=list)
    model_architectures: List[str] = Field(default_factory=list)
    evaluation_metrics: List[str] = Field(default_factory=list)
    experimental_results: List[str] = Field(default_factory=list)
    limitations: List[str] = Field(default_factory=list)
    future_work: List[str] = Field(default_factory=list)
    references: List[str] = Field(default_factory=list)
    source_pages: Dict[str, List[int]] = Field(default_factory=dict)
    used_fallback: bool = False
    fallback_note: str = ""


class PaperProfile(BaseModel):
    """Facts extracted directly from an individual paper for side-by-side comparison."""

    document_id: int
    paper_title: str
    filename: str
    research_problem: str = "Not stated in document"
    objectives: str = "Not stated in document"
    methodology: str = "Not stated in document"
    algorithms: str = "Not stated in document"
    models: str = "Not stated in document"
    datasets: str = "Not stated in document"
    experimental_setup: str = "Not stated in document"
    evaluation_metrics: str = "Not stated in document"
    results: str = "Not stated in document"
    contributions: str = "Not stated in document"
    limitations: str = "Not stated in document"
    future_work: str = "Not stated in document"
    supporting_pages: List[int] = Field(default_factory=list)


class ComparisonDimension(BaseModel):
    """One row of a side-by-side comparison table."""

    dimension: str
    values_by_paper: Dict[str, str] = Field(default_factory=dict)


class ComparisonResult(BaseModel):
    """Comparison output separating extracted facts from AI interpretations."""

    paper_titles: List[str] = Field(default_factory=list)
    extracted_profiles: List[PaperProfile] = Field(default_factory=list)
    comparison_table: List[ComparisonDimension] = Field(default_factory=list)
    # Clearly labeled AI-generated interpretations
    similarities: List[str] = Field(default_factory=list)
    differences: List[str] = Field(default_factory=list)
    strengths_and_weaknesses: Dict[str, Dict[str, List[str]]] = Field(default_factory=dict)
    methodological_comparison: str = ""
    research_insights: List[str] = Field(default_factory=list)
    model_name: str = ""
    used_fallback: bool = False
    fallback_note: str = ""


class DocumentedLimitation(BaseModel):
    """An explicitly stated limitation or future-work item backed by a document reference."""

    paper_title: str
    document_id: int
    page_numbers: List[int] = Field(default_factory=list)
    statement: str
    category: str = "limitation"  # limitation | future_work


class GapAnalysisReport(BaseModel):
    """Structured research gap report strictly scoped to the supplied paper collection."""

    analyzed_papers: List[str] = Field(default_factory=list)
    scope_disclaimer: str = (
        "This analysis reflects only the uploaded document collection and does not claim "
        "global novelty across the entire academic literature."
    )
    # Category 1: Explicitly documented in the papers
    explicit_limitations: List[DocumentedLimitation] = Field(default_factory=list)
    explicit_future_work: List[DocumentedLimitation] = Field(default_factory=list)
    # Category 2: Patterns observed across the uploaded papers
    recurring_limitations: List[str] = Field(default_factory=list)
    methodological_divergences: List[str] = Field(default_factory=list)
    underexplored_areas_in_collection: List[str] = Field(default_factory=list)
    # Category 3: AI-generated research opportunities
    suggested_research_directions: List[str] = Field(default_factory=list)
    potential_research_questions: List[str] = Field(default_factory=list)
    model_name: str = ""
    used_fallback: bool = False
    fallback_note: str = ""


class AssistantResponse(BaseModel):
    """Output from the interactive AI Research Assistant."""

    mode: str
    query: str
    document_grounded_answer: str = ""
    general_ai_explanation: str = ""
    citations: List[Citation] = Field(default_factory=list)
    is_document_grounded: bool = False
    model_name: str = ""
    used_fallback: bool = False
    fallback_note: str = ""
