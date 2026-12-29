"""Tests for summarization, structured extraction, paper comparison, gap analysis, and AI assistant."""

from __future__ import annotations

from modules.information_extractor import InformationExtractor
from modules.paper_comparator import PaperComparator
from modules.research_assistant import ResearchAssistant
from modules.research_gap_analyzer import ResearchGapAnalyzer
from modules.summarizer import PaperSummarizer


def test_hierarchical_summarization_and_legacy_title_mode(ingested_workspace):
    summarizer = PaperSummarizer(
        repository=ingested_workspace["repo"],
        llm_service=ingested_workspace["llm"],
    )
    doc_a = ingested_workspace["doc_a"]

    struct_sum, md = summarizer.summarize_document(
        doc_a,
        summary_type="Section-Wise Summary",
        model_name="Zephyr-7B",
        save_to_db=True,
    )
    assert struct_sum.paper_title == doc_a.title
    assert "48.6" in struct_sum.important_results
    assert struct_sum.main_contributions
    assert struct_sum.limitations
    assert struct_sum.section_summaries
    assert "## 1. Research Problem" in md
    assert "## 12. Overall Significance" in md

    # Preserved legacy title mode
    legacy_md, used_fb, _ = summarizer.summarize_by_title(
        paper_title="Attention Is All You Need",
        style="Technical",
        model_name="Mistral-7B",
        save_to_db=True,
    )
    assert not used_fb
    assert "Main Contribution" in legacy_md

    saved = ingested_workspace["repo"].list_summaries()
    assert len(saved) >= 2


def test_structured_information_extraction(ingested_workspace):
    extractor = InformationExtractor(
        repository=ingested_workspace["repo"],
        llm_service=ingested_workspace["llm"],
    )
    info = extractor.extract(ingested_workspace["doc_a"], model_name="Zephyr-7B", save_to_db=True)
    assert "SparseGraphFormer" in info.paper_title
    assert "PubMed" in info.dataset_names
    assert "PubMed" in info.dataset_sizes
    assert "ROUGE-1" in info.evaluation_metrics
    assert info.references
    assert len(ingested_workspace["repo"].list_extracted_info()) == 1


def test_multi_paper_comparison(ingested_workspace):
    comparator = PaperComparator(
        repository=ingested_workspace["repo"],
        llm_service=ingested_workspace["llm"],
    )
    result = comparator.compare(
        [ingested_workspace["doc_a"], ingested_workspace["doc_b"]],
        model_name="Zephyr-7B",
        save_to_db=True,
    )
    assert len(result.extracted_profiles) == 2
    assert len(result.comparison_table) == 12
    assert result.similarities
    assert result.differences
    assert result.methodological_comparison
    assert len(ingested_workspace["repo"].list_comparisons()) == 1


def test_research_gap_analyzer_distinguishes_evidence_and_ai(ingested_workspace):
    analyzer = ResearchGapAnalyzer(
        repository=ingested_workspace["repo"],
        llm_service=ingested_workspace["llm"],
    )
    report = analyzer.analyze(
        [ingested_workspace["doc_a"], ingested_workspace["doc_b"]],
        model_name="Zephyr-7B",
        save_to_db=True,
    )
    assert "does not claim global novelty" in report.scope_disclaimer.lower()
    assert report.explicit_limitations
    assert all(item.page_numbers for item in report.explicit_limitations)
    assert report.explicit_future_work
    assert report.recurring_limitations
    assert report.potential_research_questions
    assert len(ingested_workspace["repo"].list_gap_analyses()) == 1


def test_research_assistant_rag_grounding_and_labeling(ingested_workspace):
    assistant = ResearchAssistant(
        rag_pipeline=ingested_workspace["rag"],
        llm_service=ingested_workspace["llm"],
    )
    resp = assistant.assist(
        mode="Explain Research Methodology",
        user_input="Explain Sparse Graph Attention in this paper.",
        document_ids=[ingested_workspace["doc_a"].id],
        model_name="Zephyr-7B",
    )
    assert resp.is_document_grounded is True
    assert resp.citations
    assert "Sparse Graph Attention" in resp.document_grounded_answer
    assert "sparse attention" in resp.general_ai_explanation.lower()
