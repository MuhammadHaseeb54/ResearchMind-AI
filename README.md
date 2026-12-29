# ResearchMind AI — AI-Powered Research Paper Analysis & Intelligence Platform

**ResearchMind AI** transforms the original title-based Research Paper Summarizer (`paper_sumerizer.py`) into a complete, modular, production-oriented AI Research Paper Analysis & Intelligence Platform built with **Python, Streamlit, LangChain, HuggingFace, PyMuPDF, RapidOCR, Sentence-Transformers, FAISS, and SQLAlchemy (SQLite / PostgreSQL-ready)**.

> All original functionality — **Zephyr-7B**, **Flan-T5 Large**, **Mistral-7B**, predefined landmark papers, custom title summarization, and Simple / Technical / Beginner-Friendly styles — is preserved and upgraded, alongside full document-grounded PDF processing, OCR, RAG chat, multi-paper comparison, gap analysis, structured extraction, an interactive AI research assistant, and PDF/DOCX/Markdown/TXT report exports.

---

## Key Features

### 1. Document Upload & Processing
- Multi-PDF drag-and-drop upload with extension, file-size, empty/corruption, and PDF header validation.
- **SHA-256 hash deduplication** prevents re-processing and duplicate library entries.
- Page-wise text extraction via **PyMuPDF (`fitz`)** preserving page numbers throughout the entire pipeline.
- Automatic local **OCR via RapidOCR (ONNX)** (with optional Tesseract fallback) for scanned or low-text pages.
- Academic metadata and section heading detection (title, authors, year, abstract, keywords, section ranges).
- Rendered PDF page preview and extracted page-by-page text preview.

### 2. Intelligent Hierarchical Summarization
- Supports **6 summary styles**: Quick, Detailed, Technical, Beginner-Friendly, Executive, and Section-Wise.
- **Hierarchical summarization** for long documents: groups pages by section → summarizes sections → synthesizes a Pydantic-validated `StructuredSummary` covering all **12 academic dimensions** (problem, objectives, contributions, methodology, algorithms/models, datasets, experimental setup, evaluation metrics, results, limitations, future directions, overall significance).
- Editable Markdown output with database persistence and instant download.
- Preserves the original **Quick Title Summarizer** tab (and standalone `paper_sumerizer.py`).

### 3. RAG-Based Chat with PDF
- Complete semantic RAG pipeline: **PDF → Page Extraction/OCR → Page-Aware Chunking → Sentence-Transformers Embeddings → Persistent FAISS (`IndexFlatIP`) → Top-k Retrieval → Grounded LLM Answer**.
- Single-paper and multi-paper chat scope, persistent chat sessions, conversation history, clickable suggestion chips, and configurable `top-k`, chunk size, overlap, and similarity threshold.
- **Strict citation guarantee**: every grounded answer displays supporting filenames, exact page numbers, section headings, similarity scores, and verbatim source excerpts.
- Explicitly refuses unanswerable questions instead of fabricating citations.

### 4. Research Paper Comparison
- Select 2 or more uploaded papers for side-by-side comparison across 12 standardized dimensions.
- Clearly separates **Extracted Paper Facts** (tabular matrix with CSV/JSON export) from **AI-Generated Comparative Interpretations** (similarities, differences, per-paper strengths/weaknesses, methodological comparison, research insights).

### 5. Research Gap Analyzer
- Extracts explicitly documented limitations and future-work statements backed by document titles and page numbers.
- Strictly separates three evidence tiers:
  1. **Explicitly documented limitations & future work** (with page references).
  2. **Patterns identified across the uploaded collection** (recurring themes, methodological divergences, underexplored areas within the collection).
  3. **AI-generated potential research directions & questions**.
- Always displays an epistemic scope disclaimer so collection-level observations are never overstated as global novelty across the entire academic field.

### 6. Structured Information Extraction
- Extracts 16 structured fields (title, authors, year, abstract, keywords, objectives, methodology, dataset names & sizes, algorithms, model architectures, metrics, results, limitations, future work, references) without fabricating missing values.
- Export extracted data as JSON or CSV.

### 7. Interactive AI Research Assistant (10 Modes)
- Explain Technical Concept, Explain Research Methodology, Simplify Complex Paragraph, Generate Viva Questions, Generate MCQs with Answers, Generate Presentation Outline, Generate Literature Review Draft, Suggest Potential Research Topics, Explain Mathematical Equation, and Explain Research Findings.
- Uses FAISS RAG grounding when papers are selected and visually separates **Document-Grounded Analysis** from **General AI Knowledge**.

### 8. Professional Export & Report Generation
- Compiles document metadata, structured summaries, extracted components, gap insights, and source citations into downloadable **PDF (ReportLab)**, **DOCX (python-docx)**, **Markdown**, and **TXT** reports with saved export history.

---

## System Architecture

```mermaid
flowchart LR
    UI["Streamlit 11-Page UI (app.py)"] --> DP["DocumentProcessor (PyMuPDF + RapidOCR + Metadata)"]
    DP --> DB["SQLAlchemy Repository (SQLite / PostgreSQL)"]
    DP --> CH["Page-Aware TextChunker"]
    CH --> EM["EmbeddingManager (Sentence-Transformers)"]
    EM --> VS["Persistent FAISS Vector Store"]

    UI --> RAG["RAGPipeline (Cited QA)"]
    VS --> RAG
    RAG --> LLM["LLMService (LangChain + HuggingFace)"]

    UI --> SUM["Hierarchical PaperSummarizer"]
    UI --> EXT["InformationExtractor"]
    UI --> CMP["PaperComparator"]
    UI --> GAP["ResearchGapAnalyzer"]
    UI --> AST["ResearchAssistant"]
    UI --> REP["ReportGenerator (PDF / DOCX / MD / TXT)"]

    SUM & EXT & CMP & GAP & AST --> LLM
    SUM & EXT & CMP & GAP & REP --> DB
```

---

## Technology Stack

| Layer | Technologies |
| --- | --- |
| Frontend & App | Python 3.12, Streamlit (`st.navigation`, Light & Dark `.streamlit/config.toml`), Plotly, Pandas |
| LLM & Orchestration | LangChain (`langchain-core`, `langchain-huggingface`, `langchain-text-splitters`), HuggingFace Inference API, Pydantic v2 |
| Document & OCR | PyMuPDF (`fitz`), RapidOCR (`rapidocr-onnxruntime`), Pillow |
| Embeddings & Vector DB | Sentence-Transformers (`all-MiniLM-L6-v2`, `all-mpnet-base-v2`, `bge-small-en-v1.5`), FAISS (`faiss-cpu`) |
| Relational Storage | SQLAlchemy 2.0 + SQLite (default, zero-config; PostgreSQL-ready via `DATABASE_URL`) |
| Report Exports | ReportLab (PDF), python-docx (DOCX), Markdown, TXT |
| Testing & Security | Pytest, Streamlit `AppTest`, `python-dotenv`, log token redaction |

---

## Folder Structure

```text
Research_Paper_Sumerization/
├── .streamlit/
│   └── config.toml                 # Light + Dark academic AI SaaS theme
├── app.py                          # Main multi-page ResearchMind AI entrypoint
├── paper_sumerizer.py              # Preserved & upgraded legacy quick title summarizer
├── config/
│   ├── settings.py                 # Env settings, model & embedding registries
│   └── logging_config.py           # Logging with automatic HF token redaction
├── database/
│   ├── db.py                       # SQLAlchemy engine & session scope
│   ├── models.py                   # ORM schema (10 tables)
│   └── repository.py               # CRUD & live dashboard analytics queries
├── prompts/
│   └── templates.py                # Modern langchain_core PromptTemplates
├── services/
│   ├── llm_service.py              # Resilient LangChain + HF client, retries, JSON parsing, honest fallback
│   └── schema_models.py            # Pydantic v2 schemas for all structured outputs
├── modules/
│   ├── pdf_extractor.py            # PyMuPDF page-wise extraction, validation, page image rendering
│   ├── ocr_processor.py            # RapidOCR / Tesseract scanned-page OCR
│   ├── metadata_extractor.py       # Academic title/author/year/abstract/section extraction
│   ├── document_processor.py       # Validation, SHA-256 deduplication, ingestion orchestration
│   ├── text_chunker.py             # Page-preserving & section-preserving chunking
│   ├── embedding_manager.py        # Lazy-loaded batched Sentence-Transformers with cache
│   ├── vector_store.py             # Persistent FAISS IndexFlatIP + metadata sidecar
│   ├── rag_pipeline.py             # Semantic retrieval, citation mapping, refusal on missing info
│   ├── summarizer.py               # Hierarchical PDF summarization + legacy title mode
│   ├── information_extractor.py    # 16-field structured extractor
│   ├── paper_comparator.py         # Multi-paper comparison engine
│   ├── research_gap_analyzer.py    # Documented limitations vs collection patterns vs AI ideas
│   ├── research_assistant.py       # 10-mode interactive RAG + conceptual assistant
│   └── report_generator.py         # PDF, DOCX, Markdown, TXT report exports
├── ui/
│   ├── state.py                    # Session state & @st.cache_resource singletons
│   └── components.py               # Reusable cards, selectors, citations, status badges
├── app_pages/                      # 11 Streamlit pages (Dashboard through Settings)
├── data/
│   ├── uploads/                    # Persisted uploaded PDFs
│   ├── processed/                  # Extracted page JSON artifacts
│   ├── vector_db/                  # Persisted FAISS index + chunk metadata
│   └── exports/                    # Generated PDF/DOCX/MD/TXT reports
├── tests/
│   ├── sample_dataset.py           # Synthetic academic PDFs + scanned OCR PDF + QA ground truth
│   ├── conftest.py                 # Isolated DB/FAISS/LLM fixtures
│   ├── test_pdf_and_ocr.py
│   ├── test_chunking_and_vector_store.py
│   ├── test_rag_and_citations.py
│   ├── test_summarizer_and_analysis.py
│   ├── test_reports_and_db.py
│   └── test_streamlit_app.py       # Headless AppTest across all 11 pages + legacy app
├── .env.example
├── .gitignore
├── requirements.txt
└── README.md
```

---

## Installation & Setup (Windows PowerShell / VS Code)

### 1. Clone or open the workspace

```powershell
cd d:\University\Development\Research_Paper_Sumerization
```

### 2. (Recommended) Create and activate a virtual environment

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```powershell
pip install -r requirements.txt
```

### 4. Configure your HuggingFace API Token

1. Create a free account at [https://huggingface.co](https://huggingface.co).
2. Go to **Settings → Access Tokens** ([https://huggingface.co/settings/tokens](https://huggingface.co/settings/tokens)) and create a **Read** (or Inference) token.
3. Copy `.env.example` to `.env`:

```powershell
Copy-Item .env.example .env
```

4. Open `.env` and set your token:

```dotenv
HUGGINGFACEHUB_API_TOKEN=hf_your_real_token_here
```

> You can also enter a session-only token inside the app's **Settings** page without editing `.env`. If no token is configured, PDF upload, OCR, FAISS semantic search, and local extractive fallback analysis still work honestly with clear banners indicating offline extractive mode.

---

## Running the Application

### Next.js Premium SaaS Frontend + FastAPI REST Backend

Run the Python FastAPI REST API (`http://127.0.0.1:8000`) and the Next.js App Router frontend (`http://localhost:3000`) side-by-side:

```powershell
# Terminal 1 — Start Python FastAPI REST API (connects all AI/RAG/OCR/DB modules)
python -m uvicorn api.server:app --host 127.0.0.1 --port 8000 --reload

# Terminal 2 — Install & launch Next.js App Router frontend
cd frontend
npm.cmd install
npm.cmd run dev
```

### Full ResearchMind AI Platform (Streamlit 11 Pages)

```powershell
streamlit run app.py
```

Open the URL printed in your terminal (default: `http://localhost:8501`). Switch between **Light** and **Dark** themes anytime from the top-right **⋮ → Settings** menu.

### Preserved Legacy Quick Title Summarizer

```powershell
streamlit run paper_sumerizer.py
```

---

## Running Tests & Evaluation Dataset

Run the complete automated test suite (PDF extraction, RapidOCR on a scanned PDF, metadata extraction, page-aware chunking, FAISS persistence, RAG citation accuracy on `tests/sample_dataset.py`, summarization, comparison, gap analysis, PDF/DOCX/MD/TXT report exports, token log redaction, and headless `AppTest` verification of all 11 pages):

```powershell
# Run the real (zero-mock) 7-stage end-to-end AI pipeline verification benchmark
python scripts/verify_ai_pipeline.py

# Run the full pytest + Streamlit AppTest suite
python -m pytest tests/ -v
```

---

## AI Pipeline & RAG Workflow

1. **Ingestion**: Uploaded PDFs are validated, hashed with SHA-256 to prevent duplicates, extracted page-by-page with PyMuPDF, OCR'd via RapidOCR for scanned pages, and persisted in SQLite (`documents` + `document_pages`).
2. **Indexing**: Each page is split independently by `TextChunker` so every chunk retains `(document_id, filename, paper_title, page_number, section_heading)`. Batched L2-normalized embeddings from Sentence-Transformers are stored in a persistent FAISS `IndexFlatIP` index (`data/vector_db/researchmind.faiss`) paired with `chunks_metadata.json`.
3. **Retrieval & Grounded QA**: Incoming questions are embedded and matched via cosine similarity with optional `document_ids` filtering and `min_similarity` gating. When no chunks clear the threshold, the pipeline explicitly refuses to guess and returns zero fabricated citations.
4. **Hierarchical Summarization**: Long papers are grouped by section headings, summarized per section, and synthesized into a Pydantic-validated JSON structure (`StructuredSummary`) covering all 12 academic dimensions.

---

## Database Explanation & PostgreSQL Upgrade

Relational metadata (documents, pages, summaries, chat sessions, chat messages, comparisons, gap analyses, structured extractions, exported reports, and activity logs) is stored in SQLite (`data/researchmind.db`) via SQLAlchemy 2.0, completely separate from FAISS vector files (`data/vector_db/`).

To migrate to PostgreSQL in production, simply update `DATABASE_URL` in `.env` (with `psycopg2-binary` installed):

```dotenv
DATABASE_URL=postgresql+psycopg2://user:password@localhost:5432/researchmind
```

---

## Generating Screenshots

To capture documentation screenshots locally:
1. Run `streamlit run app.py`.
2. Upload 2 sample research PDFs on **Upload research papers** (you can generate synthetic test PDFs via `python -c "from pathlib import Path; from tests.sample_dataset import *; create_academic_pdf(Path('demo_a.pdf'), PAPER_A_PAGES)"`).
3. Capture screenshots of **Dashboard**, **AI summarization**, **Chat with research paper**, **Research paper comparison**, and **Research gap analysis** in both Light and Dark themes.

---

## Troubleshooting

- **HuggingFace 410 / 404 / 503 model errors**: Some older community models (`Zephyr-7B`, `Mistral-7B v0.1`, `Flan-T5`) may occasionally be cold or unhosted on free Inference Providers. Switch to `Qwen2.5-7B-Instruct`, `Llama-3.1-8B-Instruct`, or `Mistral-7B-v0.3` in the model selector or **Settings**.
- **First-run embedding download**: The first time Sentence-Transformers loads `all-MiniLM-L6-v2` (~90 MB), it downloads the model weights to your local HuggingFace cache; subsequent runs are instant.
- **Switching embedding models**: If you change the embedding model in **Settings**, click **Rebuild FAISS index for all papers** so vector dimensions stay aligned.
- **Windows DLL load error for PyTorch / ONNXRuntime (`msvcp140_1.dll`)**: Install the official **Microsoft Visual C++ 2015–2022 Redistributable (x64)** from Microsoft to enable full neural `SentenceTransformer` embeddings and `RapidOCR`. Even without it, ResearchMind AI automatically falls back cleanly to local `scikit-learn` hashing vectors and built-in **Windows 10/11 WinRT OCR** so the application stays 100% functional.

---

## Limitations & Future Improvements

- **Limitations**: Remote generative synthesis depends on HuggingFace Inference API availability and rate limits; complex multi-column mathematical tables or equations in PDFs may lose spatial layout during plain-text extraction.
- **Future improvements**: Hybrid BM25 + dense reranking (cross-encoder), vision-language figure/table understanding, BibTeX/Zotero library sync, multi-user authentication, and async background ingestion workers.
