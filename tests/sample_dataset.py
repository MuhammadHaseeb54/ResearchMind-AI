"""Synthetic academic evaluation dataset (multi-page PDFs + scanned OCR PDF + QA ground truth)."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path
from typing import Dict, List

from PIL import Image, ImageDraw
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer


PAPER_A_PAGES = [
    (
        "SparseGraphFormer: Efficient Long-Document Transformer with Adaptive Graph Attention\n"
        "Alice Chen, Marcus Patel, Elena Novak\n"
        "Published 2025\n\n"
        "Abstract\n"
        "Standard Transformer architectures incur quadratic O(n^2) attention complexity on long scientific papers. "
        "We propose SparseGraphFormer, a hybrid architecture combining local sliding-window attention with "
        "learned citation-graph global tokens. Evaluated on the PubMed and arXiv summarization benchmarks, "
        "SparseGraphFormer achieves a ROUGE-1 score of 48.6 and reduces GPU memory usage by 42% compared to BERT and Longformer.\n\n"
        "Keywords: Transformer, Long-Document Summarization, Graph Attention, Efficiency\n\n"
        "1. Introduction\n"
        "Processing full-length academic articles remains a major bottleneck for neural language models. "
        "Existing dense attention mechanisms struggle when document lengths exceed 8,192 tokens."
    ),
    (
        "2. Methodology\n"
        "Our objective is to model both fine-grained paragraph context and cross-section structural dependencies. "
        "SparseGraphFormer constructs a document graph where each section heading acts as a hub node connected "
        "via Sparse Graph Attention (SGA). We optimize the model using AdamW with a cosine learning rate schedule, "
        "batch size 32, and LoRA adapters over 12 epochs on 4 NVIDIA A100 GPUs.\n\n"
        "3. Experimental Setup and Datasets\n"
        "We evaluate on two public datasets: PubMed (133k biomedical articles) and arXiv (215k scientific papers). "
        "Evaluation metrics include ROUGE-1, ROUGE-L, F1-score, and inference Latency."
    ),
    (
        "4. Experimental Results\n"
        "SparseGraphFormer outperforms strong baselines across both corpora. On PubMed it achieves 48.6 ROUGE-1 "
        "and 44.1 ROUGE-L, an improvement of +2.4 points over the dense Transformer baseline. "
        "Inference latency drops from 410 ms to 238 ms per paper.\n\n"
        "5. Limitations and Future Work\n"
        "A primary limitation is that SparseGraphFormer relies on accurate section heading segmentation and "
        "shows higher computational cost during initial graph construction for unstructured OCR text. "
        "Additionally, performance degrades on out-of-distribution clinical notes.\n"
        "In future work, we plan to extend our approach to multimodal figure-and-table reasoning and "
        "investigate cross-domain generalization under tighter memory constraints.\n\n"
        "References\n"
        "[1] Vaswani et al. Attention Is All You Need. NeurIPS 2017.\n"
        "[2] Beltagy et al. Longformer: The Long-Document Transformer. 2020."
    ),
]

PAPER_B_PAGES = [
    (
        "MedRAG-Verify: Grounded Clinical Question Answering with Dual-Encoder Retrieval\n"
        "David Kim, Priya Nair\n"
        "Published 2024\n\n"
        "Abstract\n"
        "Large language models frequently hallucinate unsupported clinical claims. We introduce MedRAG-Verify, "
        "a retrieval-augmented generation pipeline combining BM25 lexical search with FAISS dense indexing "
        "over BioASQ and PubMed clinical abstracts. MedRAG-Verify reaches 91.4% Accuracy and 0.89 F1-score "
        "with strict sentence-level citation verification.\n\n"
        "Keywords: RAG, FAISS, Clinical QA, Citation Verification\n\n"
        "1. Introduction\n"
        "Trustworthy biomedical AI requires verifiable page and passage provenance for every generated answer."
    ),
    (
        "2. Proposed Method\n"
        "MedRAG-Verify employs a two-stage hybrid retrieval algorithm: BM25 retrieves top-50 candidates, followed by "
        "dense re-ranking using a fine-tuned RoBERTa encoder stored in FAISS. A citation verifier checks entailment "
        "between every answer claim and its retrieved evidence chunks.\n\n"
        "3. Datasets and Results\n"
        "We benchmark on BioASQ (4,700 biomedical questions) and PubMedQA (1,000 expert-annotated samples). "
        "Using Accuracy, F1-score, and Precision as evaluation metrics, MedRAG-Verify achieves 91.4% Accuracy "
        "and reduces unsupported claims by 63% relative to ungrounded GPT-3 baselines.\n\n"
        "4. Limitations and Future Work\n"
        "A notable limitation is sensitivity to chunk size and ocr noise in scanned hospital PDFs, as well as "
        "higher latency introduced by the entailment verification stage. Another drawback is limited evaluation "
        "outside English biomedical datasets.\n"
        "Future research should explore multilingual retrieval and adaptive chunking strategies.\n\n"
        "References\n"
        "[1] Lewis et al. Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks. NeurIPS 2020."
    ),
]

# Ground-truth evaluation queries with expected page numbers and answer tokens
EVAL_QA_DATASET: List[Dict[str, object]] = [
    {
        "paper": "paper_a",
        "question": "What ROUGE-1 score did SparseGraphFormer achieve on PubMed?",
        "expected_pages": [1, 3],
        "expected_keywords": ["48.6", "pubmed"],
    },
    {
        "paper": "paper_a",
        "question": "Which optimizer and batch size were used to train SparseGraphFormer?",
        "expected_pages": [2],
        "expected_keywords": ["adamw", "32"],
    },
    {
        "paper": "paper_a",
        "question": "What limitations are documented in SparseGraphFormer?",
        "expected_pages": [3],
        "expected_keywords": ["limitation", "segmentation"],
    },
    {
        "paper": "paper_b",
        "question": "What accuracy did MedRAG-Verify reach and which datasets were used?",
        "expected_pages": [1, 2],
        "expected_keywords": ["91.4", "bioasq"],
    },
]


def create_academic_pdf(path: Path, pages_text: List[str], title: str = "", author: str = "") -> Path:
    """Create a real multi-page academic PDF using ReportLab."""
    doc = SimpleDocTemplate(str(path), pagesize=LETTER, title=title, author=author)
    styles = getSampleStyleSheet()
    story = []
    for idx, page_text in enumerate(pages_text):
        for para in page_text.split("\n"):
            if para.strip():
                story.append(Paragraph(para.strip(), styles["Normal"]))
                story.append(Spacer(1, 4))
        if idx < len(pages_text) - 1:
            story.append(PageBreak())
    doc.build(story)
    return path


def create_scanned_image_pdf(path: Path, text_lines: List[str]) -> Path:
    """Create a scanned image-only PDF (no text layer) to verify OCR extraction end-to-end."""
    import pymupdf

    img = Image.new("RGB", (1200, 1500), color="white")
    draw = ImageDraw.Draw(img)
    y = 100
    for line in text_lines:
        # Draw at scale by rendering on a temporary small image and scaling up for crisp OCR
        small = Image.new("RGB", (480, 42), color="white")
        sdraw = ImageDraw.Draw(small)
        sdraw.text((10, 10), line, fill="black")
        scaled = small.resize((1080, 96))
        img.paste(scaled, (60, y))
        y += 120

    buf = BytesIO()
    img.save(buf, format="PNG")
    img_bytes = buf.getvalue()

    pdf = pymupdf.open()
    page = pdf.new_page(width=595, height=842)
    page.insert_image(page.rect, stream=img_bytes)
    pdf.save(str(path))
    pdf.close()
    return path
