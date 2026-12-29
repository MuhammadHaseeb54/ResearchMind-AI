"""FastAPI REST API exposing all ResearchMind AI Python backend services."""

from __future__ import annotations

import json
import os
from dataclasses import asdict
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field

from config.logging_config import get_logger, setup_logging
from config.settings import (
    EMBEDDING_MODELS,
    LEGACY_SUMMARY_STYLES,
    MODEL_REGISTRY,
    PREDEFINED_PAPERS,
    SUMMARY_STYLES,
    get_settings,
)
from database.repository import ResearchRepository
from modules.document_processor import DocumentProcessor
from modules.embedding_manager import EmbeddingManager
from modules.information_extractor import InformationExtractor
from modules.paper_comparator import PaperComparator
from modules.pdf_extractor import PDFExtractor
from modules.rag_pipeline import RAGPipeline
from modules.report_generator import ReportGenerator
from modules.research_assistant import ASSISTANT_MODES, ResearchAssistant
from modules.research_gap_analyzer import ResearchGapAnalyzer
from modules.summarizer import PaperSummarizer
from modules.vector_store import FAISSVectorStore
from services.llm_service import LLMService

settings = get_settings()
setup_logging(settings.log_level, settings.data_dir / "researchmind.log")
logger = get_logger("api")


class _RuntimeState:
    """Singleton container holding shared Python AI services for FastAPI."""

    def __init__(self) -> None:
        self.repo = ResearchRepository()
        self.llm = LLMService()
        self.embedding_model_name = settings.embedding_model
        self.embedding_manager = EmbeddingManager(model_name=self.embedding_model_name)
        self.vector_store = FAISSVectorStore(embedding_manager=self.embedding_manager)
        self.processor = DocumentProcessor(repository=self.repo)
        self.rag = RAGPipeline(
            repository=self.repo,
            vector_store=self.vector_store,
            llm_service=self.llm,
        )
        self.summarizer = PaperSummarizer(repository=self.repo, llm_service=self.llm)
        self.extractor = InformationExtractor(repository=self.repo, llm_service=self.llm)
        self.comparator = PaperComparator(
            repository=self.repo, llm_service=self.llm, extractor=self.extractor
        )
        self.gap_analyzer = ResearchGapAnalyzer(repository=self.repo, llm_service=self.llm)
        self.assistant = ResearchAssistant(rag_pipeline=self.rag, llm_service=self.llm)
        self.report_generator = ReportGenerator(repository=self.repo)

        # Mutable runtime configuration overrides
        self.active_model = settings.default_llm_model
        self.temperature = settings.llm_temperature
        self.max_new_tokens = settings.llm_max_new_tokens
        self.chunk_size = settings.chunk_size
        self.chunk_overlap = settings.chunk_overlap
        self.rag_top_k = settings.rag_top_k
        self.rag_min_similarity = settings.rag_min_similarity

    def switch_embedding_model(self, model_name: str) -> None:
        if model_name != self.embedding_model_name:
            self.embedding_model_name = model_name
            self.embedding_manager = EmbeddingManager(model_name=model_name)
            self.vector_store = FAISSVectorStore(embedding_manager=self.embedding_manager)
            self.rag = RAGPipeline(
                repository=self.repo,
                vector_store=self.vector_store,
                llm_service=self.llm,
            )
            self.assistant = ResearchAssistant(rag_pipeline=self.rag, llm_service=self.llm)


state = _RuntimeState()

app = FastAPI(
    title="ResearchMind AI API",
    version="1.0.0",
    description="REST API for ResearchMind AI — PDF extraction, OCR, FAISS RAG, summarization, comparison, gap analysis, and exports.",
)

_extra_origins = [
    o.strip() for o in os.getenv("CORS_ORIGINS", "").split(",") if o.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:3001",
        "http://127.0.0.1:3001",
        *_extra_origins,
    ],
    allow_origin_regex=r"https://.*\.vercel\.app",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Serializers & Request Schemas
# ---------------------------------------------------------------------------
def _serialize_doc(doc) -> Dict[str, Any]:
    try:
        sections = json.loads(doc.sections_json or "[]")
    except json.JSONDecodeError:
        sections = []
    return {
        "id": doc.id,
        "file_hash": doc.file_hash,
        "filename": doc.filename,
        "file_size_bytes": doc.file_size_bytes,
        "title": doc.title,
        "authors": doc.authors or "",
        "publication_year": doc.publication_year or "",
        "abstract": doc.abstract or "",
        "keywords": doc.keywords or "",
        "sections": sections,
        "page_count": doc.page_count,
        "word_count": doc.word_count,
        "char_count": doc.char_count,
        "ocr_pages_count": doc.ocr_pages_count,
        "chunk_count": doc.chunk_count,
        "is_indexed": bool(doc.is_indexed),
        "processing_status": doc.processing_status,
        "processing_time_sec": round(float(doc.processing_time_sec or 0.0), 3),
        "created_at": doc.created_at.isoformat() if doc.created_at else "",
    }


def _serialize_summary(s) -> Dict[str, Any]:
    try:
        structured = json.loads(s.structured_json or "{}")
    except json.JSONDecodeError:
        structured = {}
    return {
        "id": s.id,
        "document_id": s.document_id,
        "paper_title": s.paper_title,
        "summary_type": s.summary_type,
        "model_name": s.model_name,
        "is_grounded": bool(s.is_grounded),
        "structured": structured,
        "rendered_markdown": s.rendered_markdown,
        "processing_time_sec": round(float(s.processing_time_sec or 0.0), 3),
        "created_at": s.created_at.isoformat() if s.created_at else "",
    }


class SummarizeDocRequest(BaseModel):
    document_id: int
    summary_type: str = "Detailed Summary"
    model_name: Optional[str] = None


class SummarizeTitleRequest(BaseModel):
    paper_title: str
    style: str = "Simple"
    model_name: Optional[str] = None


class UpdateSummaryRequest(BaseModel):
    rendered_markdown: str


class CreateChatSessionRequest(BaseModel):
    title: str = "Research Chat"
    document_ids: List[int] = Field(default_factory=list)
    model_name: Optional[str] = None


class AskChatRequest(BaseModel):
    question: str
    document_ids: Optional[List[int]] = None
    model_name: Optional[str] = None
    top_k: Optional[int] = None
    min_similarity: Optional[float] = None


class CompareRequest(BaseModel):
    document_ids: List[int]
    model_name: Optional[str] = None


class GapAnalysisRequest(BaseModel):
    document_ids: List[int]
    model_name: Optional[str] = None


class ExtractInfoRequest(BaseModel):
    document_id: int
    model_name: Optional[str] = None


class AssistantRequest(BaseModel):
    mode: str
    user_input: str
    document_ids: Optional[List[int]] = None
    model_name: Optional[str] = None
    top_k: Optional[int] = None


class GenerateReportRequest(BaseModel):
    document_id: int
    report_format: str = "pdf"
    summary_id: Optional[int] = None
    include_gap: bool = False
    include_comparison: bool = False


class UpdateSettingsRequest(BaseModel):
    hf_api_token: Optional[str] = None
    active_model: Optional[str] = None
    temperature: Optional[float] = None
    max_new_tokens: Optional[int] = None
    embedding_model: Optional[str] = None
    chunk_size: Optional[int] = None
    chunk_overlap: Optional[int] = None
    rag_top_k: Optional[int] = None
    rag_min_similarity: Optional[float] = None


# ---------------------------------------------------------------------------
# Health & Dashboard
# ---------------------------------------------------------------------------
@app.get("/")
def root() -> Dict[str, Any]:
    return {
        "status": "ok",
        "app": settings.app_name,
        "health": "/api/health",
    }


@app.get("/api/health")
def health() -> Dict[str, Any]:
    return {
        "status": "ok",
        "app": settings.app_name,
        "has_hf_token": state.llm.has_api_token,
        "active_model": state.active_model,
        "embedding_backend": state.embedding_manager.backend_info,
        "ocr_backend": state.processor.ocr_processor.backend_name,
        "vector_stats": state.vector_store.stats(),
    }


@app.get("/api/dashboard")
def get_dashboard() -> Dict[str, Any]:
    stats = state.repo.get_dashboard_stats()
    docs = [_serialize_doc(d) for d in state.repo.list_documents()[:8]]
    summaries = [_serialize_summary(s) for s in state.repo.list_summaries(limit=6)]
    reports = [
        {
            "id": r.id,
            "title": r.title,
            "report_format": r.report_format,
            "filename": Path(r.file_path).name,
            "exists": Path(r.file_path).exists(),
            "created_at": r.created_at.isoformat() if r.created_at else "",
        }
        for r in state.repo.list_exported_reports(limit=6)
    ]
    return {
        "stats": stats,
        "vector_stats": state.vector_store.stats(),
        "has_hf_token": state.llm.has_api_token,
        "active_model": state.active_model,
        "embedding_backend": state.embedding_manager.backend_info,
        "ocr_backend": state.processor.ocr_processor.backend_name,
        "recent_documents": docs,
        "recent_summaries": summaries,
        "recent_reports": reports,
    }


# ---------------------------------------------------------------------------
# Documents & Upload
# ---------------------------------------------------------------------------
@app.get("/api/documents")
def list_documents(q: str = Query(default="")) -> Dict[str, Any]:
    docs = state.repo.list_documents(search_query=q)
    return {"documents": [_serialize_doc(d) for d in docs]}


@app.post("/api/documents/upload")
async def upload_documents(
    files: List[UploadFile] = File(...),
    enable_ocr: bool = Form(default=True),
    auto_index: bool = Form(default=True),
) -> Dict[str, Any]:
    results = []
    for up in files:
        content = await up.read()
        index_fn = (
            (
                lambda doc: state.rag.index_document(
                    doc, chunk_size=state.chunk_size, chunk_overlap=state.chunk_overlap
                )
            )
            if auto_index
            else None
        )
        res = state.processor.process_upload(
            file_bytes=content,
            filename=up.filename or "paper.pdf",
            enable_ocr=enable_ocr,
            index_callback=index_fn,
        )
        results.append(
            {
                "filename": up.filename,
                "success": not bool(res.error),
                "is_duplicate": res.is_duplicate,
                "ocr_pages_processed": res.ocr_pages_processed,
                "chunks_indexed": res.chunks_indexed,
                "error": res.error,
                "message": res.message,
                "document": _serialize_doc(res.document) if res.document else None,
            }
        )
    return {"results": results}


@app.get("/api/documents/{doc_id}")
def get_document(doc_id: int) -> Dict[str, Any]:
    doc = state.repo.get_document(doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    pages = state.repo.get_document_pages(doc_id)
    return {
        "document": _serialize_doc(doc),
        "pages": [
            {
                "page_number": p.page_number,
                "text": p.text,
                "char_count": p.char_count,
                "used_ocr": bool(p.used_ocr),
                "section_heading": p.section_heading or "",
            }
            for p in pages
        ],
    }


@app.get("/api/documents/{doc_id}/page/{page_number}/image")
def get_document_page_image(doc_id: int, page_number: int) -> Response:
    doc = state.repo.get_document(doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    pdf_path = Path(doc.stored_path)
    if not pdf_path.exists():
        raise HTTPException(status_code=404, detail="PDF file missing on disk")
    png = PDFExtractor.render_page_image(pdf_path, page_number=page_number, dpi=135)
    return Response(content=png, media_type="image/png")


@app.post("/api/documents/{doc_id}/reindex")
def reindex_document(doc_id: int) -> Dict[str, Any]:
    doc = state.repo.get_document(doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    chunks = state.rag.index_document(
        doc, chunk_size=state.chunk_size, chunk_overlap=state.chunk_overlap
    )
    return {"document_id": doc_id, "chunks_indexed": chunks}


@app.post("/api/documents/reindex-all")
def reindex_all_documents() -> Dict[str, Any]:
    total = state.rag.reindex_all_documents(
        chunk_size=state.chunk_size, chunk_overlap=state.chunk_overlap
    )
    return {"total_chunks_indexed": total}


@app.delete("/api/documents/{doc_id}")
def delete_document(doc_id: int) -> Dict[str, Any]:
    state.vector_store.delete_document(doc_id)
    ok = state.repo.delete_document(doc_id, remove_file=True)
    if not ok:
        raise HTTPException(status_code=404, detail="Document not found")
    return {"deleted": True, "document_id": doc_id}


# ---------------------------------------------------------------------------
# Summarization
# ---------------------------------------------------------------------------
@app.post("/api/summarize/document")
def summarize_document(req: SummarizeDocRequest) -> Dict[str, Any]:
    doc = state.repo.get_document(req.document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    model = req.model_name or state.active_model
    summary_obj, md = state.summarizer.summarize_document(
        doc, summary_type=req.summary_type, model_name=model, save_to_db=True
    )
    saved = state.repo.list_summaries(document_id=doc.id, limit=1)
    return {
        "summary_id": saved[0].id if saved else None,
        "structured": summary_obj.model_dump(),
        "rendered_markdown": md,
        "model_name": model,
    }


@app.post("/api/summarize/title")
def summarize_by_title(req: SummarizeTitleRequest) -> Dict[str, Any]:
    if not req.paper_title.strip():
        raise HTTPException(status_code=400, detail="paper_title is required")
    model = req.model_name or state.active_model
    md, used_fb, fb_reason = state.summarizer.summarize_by_title(
        paper_title=req.paper_title.strip(),
        style=req.style,
        model_name=model,
        save_to_db=True,
    )
    return {
        "paper_title": req.paper_title.strip(),
        "style": req.style,
        "model_name": model,
        "rendered_markdown": md,
        "used_fallback": used_fb,
        "fallback_note": fb_reason,
    }


@app.get("/api/summaries")
def list_summaries(document_id: Optional[int] = None) -> Dict[str, Any]:
    items = state.repo.list_summaries(document_id=document_id, limit=50)
    return {"summaries": [_serialize_summary(s) for s in items]}


@app.patch("/api/summaries/{summary_id}")
def update_summary(summary_id: int, req: UpdateSummaryRequest) -> Dict[str, Any]:
    updated = state.repo.update_summary_markdown(summary_id, req.rendered_markdown)
    if not updated:
        raise HTTPException(status_code=404, detail="Summary not found")
    return {"summary": _serialize_summary(updated)}


# ---------------------------------------------------------------------------
# RAG Chat with PDF
# ---------------------------------------------------------------------------
@app.get("/api/chat/sessions")
def list_chat_sessions() -> Dict[str, Any]:
    sessions = state.repo.list_chat_sessions(limit=50)
    return {
        "sessions": [
            {
                "id": s.id,
                "title": s.title,
                "document_ids": json.loads(s.document_ids_json or "[]"),
                "model_name": s.model_name,
                "created_at": s.created_at.isoformat() if s.created_at else "",
                "updated_at": s.updated_at.isoformat() if s.updated_at else "",
            }
            for s in sessions
        ]
    }


@app.post("/api/chat/sessions")
def create_chat_session(req: CreateChatSessionRequest) -> Dict[str, Any]:
    sess = state.repo.create_chat_session(
        title=req.title or "Research Chat",
        document_ids=req.document_ids,
        model_name=req.model_name or state.active_model,
    )
    return {
        "session": {
            "id": sess.id,
            "title": sess.title,
            "document_ids": json.loads(sess.document_ids_json or "[]"),
            "model_name": sess.model_name,
            "created_at": sess.created_at.isoformat() if sess.created_at else "",
            "updated_at": sess.updated_at.isoformat() if sess.updated_at else "",
        }
    }


@app.delete("/api/chat/sessions/{session_id}")
def delete_chat_session(session_id: int) -> Dict[str, Any]:
    ok = state.repo.delete_chat_session(session_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Chat session not found")
    return {"deleted": True}


@app.get("/api/chat/sessions/{session_id}/messages")
def get_chat_messages(session_id: int) -> Dict[str, Any]:
    msgs = state.repo.get_chat_messages(session_id)
    return {
        "messages": [
            {
                "id": m.id,
                "session_id": m.session_id,
                "role": m.role,
                "content": m.content,
                "citations": json.loads(m.citations_json or "[]"),
                "model_name": m.model_name,
                "grounded": bool(m.grounded),
                "created_at": m.created_at.isoformat() if m.created_at else "",
            }
            for m in msgs
        ]
    }


@app.post("/api/chat/sessions/{session_id}/ask")
def ask_chat(session_id: int, req: AskChatRequest) -> Dict[str, Any]:
    if not req.question.strip():
        raise HTTPException(status_code=400, detail="Question cannot be empty")
    history = state.repo.get_chat_messages(session_id)
    history_dicts = [{"role": m.role, "content": m.content} for m in history]

    user_msg = state.repo.add_chat_message(
        session_id=session_id, role="user", content=req.question.strip()
    )
    ans = state.rag.answer_question(
        req.question.strip(),
        document_ids=req.document_ids,
        chat_history=history_dicts,
        model_name=req.model_name or state.active_model,
        top_k=req.top_k or state.rag_top_k,
        min_similarity=(
            state.rag_min_similarity if req.min_similarity is None else req.min_similarity
        ),
    )
    assistant_msg = state.repo.add_chat_message(
        session_id=session_id,
        role="assistant",
        content=ans.answer,
        citations=[c.model_dump() for c in ans.citations],
        model_name=ans.model_name,
        grounded=ans.sufficient_context,
    )
    return {
        "user_message": {
            "id": user_msg.id,
            "role": "user",
            "content": user_msg.content,
            "citations": [],
            "created_at": user_msg.created_at.isoformat() if user_msg.created_at else "",
        },
        "assistant_message": {
            "id": assistant_msg.id,
            "role": "assistant",
            "content": ans.answer,
            "citations": [c.model_dump() for c in ans.citations],
            "model_name": ans.model_name,
            "grounded": ans.sufficient_context,
            "used_fallback": ans.used_fallback,
            "fallback_note": ans.fallback_note,
            "created_at": assistant_msg.created_at.isoformat() if assistant_msg.created_at else "",
        },
    }


# ---------------------------------------------------------------------------
# Comparison, Research Gaps, Information Extraction, AI Assistant
# ---------------------------------------------------------------------------
@app.post("/api/compare")
def compare_papers(req: CompareRequest) -> Dict[str, Any]:
    docs = [d for d in (state.repo.get_document(i) for i in req.document_ids) if d is not None]
    if len(docs) < 2:
        raise HTTPException(status_code=400, detail="Select at least two valid uploaded papers")
    result = state.comparator.compare(
        docs, model_name=req.model_name or state.active_model, save_to_db=True
    )
    return {"comparison": result.model_dump()}


@app.get("/api/comparisons")
def list_comparisons() -> Dict[str, Any]:
    items = state.repo.list_comparisons(limit=30)
    return {
        "comparisons": [
            {
                "id": c.id,
                "title": c.title,
                "document_ids": json.loads(c.document_ids_json or "[]"),
                "model_name": c.model_name,
                "result": json.loads(c.result_json or "{}"),
                "created_at": c.created_at.isoformat() if c.created_at else "",
            }
            for c in items
        ]
    }


@app.post("/api/gaps")
def analyze_gaps(req: GapAnalysisRequest) -> Dict[str, Any]:
    docs = [d for d in (state.repo.get_document(i) for i in req.document_ids) if d is not None]
    if not docs:
        raise HTTPException(status_code=400, detail="Select at least one valid uploaded paper")
    report = state.gap_analyzer.analyze(
        docs, model_name=req.model_name or state.active_model, save_to_db=True
    )
    return {"report": report.model_dump()}


@app.get("/api/gaps")
def list_gaps() -> Dict[str, Any]:
    items = state.repo.list_gap_analyses(limit=30)
    return {
        "analyses": [
            {
                "id": g.id,
                "title": g.title,
                "document_ids": json.loads(g.document_ids_json or "[]"),
                "model_name": g.model_name,
                "result": json.loads(g.result_json or "{}"),
                "created_at": g.created_at.isoformat() if g.created_at else "",
            }
            for g in items
        ]
    }


@app.post("/api/extract")
def extract_information(req: ExtractInfoRequest) -> Dict[str, Any]:
    doc = state.repo.get_document(req.document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    info = state.extractor.extract(
        doc, model_name=req.model_name or state.active_model, save_to_db=True
    )
    return {"extraction": info.model_dump()}


@app.get("/api/extractions")
def list_extractions(document_id: Optional[int] = None) -> Dict[str, Any]:
    items = state.repo.list_extracted_info(document_id=document_id, limit=30)
    return {
        "extractions": [
            {
                "id": e.id,
                "document_id": e.document_id,
                "model_name": e.model_name,
                "result": json.loads(e.result_json or "{}"),
                "created_at": e.created_at.isoformat() if e.created_at else "",
            }
            for e in items
        ]
    }


@app.post("/api/assistant")
def run_assistant(req: AssistantRequest) -> Dict[str, Any]:
    if not req.user_input.strip():
        raise HTTPException(status_code=400, detail="user_input is required")
    resp = state.assistant.assist(
        mode=req.mode,
        user_input=req.user_input,
        document_ids=req.document_ids,
        model_name=req.model_name or state.active_model,
        top_k=req.top_k or state.rag_top_k,
    )
    return {"response": resp.model_dump()}


# ---------------------------------------------------------------------------
# Reports & Exports
# ---------------------------------------------------------------------------
@app.post("/api/reports/generate")
def generate_report(req: GenerateReportRequest) -> Dict[str, Any]:
    doc = state.repo.get_document(req.document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    summary_data = None
    model_used = state.active_model
    sums = state.repo.list_summaries(document_id=doc.id, limit=15)
    chosen_sum = None
    if req.summary_id:
        chosen_sum = next((s for s in sums if s.id == req.summary_id), None)
    elif sums:
        chosen_sum = sums[0]
    if chosen_sum:
        model_used = chosen_sum.model_name
        try:
            summary_data = json.loads(chosen_sum.structured_json or "{}")
        except json.JSONDecodeError:
            summary_data = None

    extraction_data = None
    exts = state.repo.list_extracted_info(document_id=doc.id, limit=1)
    if exts:
        try:
            extraction_data = json.loads(exts[0].result_json or "{}")
        except json.JSONDecodeError:
            extraction_data = None

    gap_data = None
    if req.include_gap:
        gaps = state.repo.list_gap_analyses(limit=1)
        if gaps:
            try:
                gap_data = json.loads(gaps[0].result_json or "{}")
            except json.JSONDecodeError:
                gap_data = None

    comp_data = None
    if req.include_comparison:
        comps = state.repo.list_comparisons(limit=1)
        if comps:
            try:
                comp_data = json.loads(comps[0].result_json or "{}")
            except json.JSONDecodeError:
                comp_data = None

    payload = ReportGenerator.build_payload_from_document(
        doc,
        summary_data=summary_data,
        extraction_data=extraction_data,
        gap_data=gap_data,
        comparison_data=comp_data,
        model_name=model_used,
    )
    out_path = state.report_generator.export(payload, req.report_format, save_record=True)
    reports = state.repo.list_exported_reports(limit=1)
    rep = reports[0] if reports else None
    return {
        "report": {
            "id": rep.id if rep else None,
            "title": payload.title,
            "report_format": req.report_format.lower(),
            "filename": out_path.name,
            "preview_markdown": ReportGenerator.render_markdown(payload),
            "created_at": rep.created_at.isoformat() if rep and rep.created_at else "",
        }
    }


@app.get("/api/reports")
def list_reports() -> Dict[str, Any]:
    reports = state.repo.list_exported_reports(limit=50)
    return {
        "reports": [
            {
                "id": r.id,
                "title": r.title,
                "report_format": r.report_format,
                "filename": Path(r.file_path).name,
                "exists": Path(r.file_path).exists(),
                "created_at": r.created_at.isoformat() if r.created_at else "",
            }
            for r in reports
        ]
    }


@app.get("/api/reports/{report_id}/download")
def download_report(report_id: int) -> FileResponse:
    reports = state.repo.list_exported_reports(limit=200)
    rep = next((r for r in reports if r.id == report_id), None)
    if not rep:
        raise HTTPException(status_code=404, detail="Report not found")
    path = Path(rep.file_path)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Report file missing on disk")
    mime_map = {
        "pdf": "application/pdf",
        "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "md": "text/markdown",
        "txt": "text/plain",
    }
    return FileResponse(
        path=str(path),
        filename=path.name,
        media_type=mime_map.get(rep.report_format, "application/octet-stream"),
    )


# ---------------------------------------------------------------------------
# Settings & Catalogs
# ---------------------------------------------------------------------------
@app.get("/api/settings")
def get_app_settings() -> Dict[str, Any]:
    return {
        "has_hf_token": state.llm.has_api_token,
        "active_model": state.active_model,
        "temperature": state.temperature,
        "max_new_tokens": state.max_new_tokens,
        "embedding_model": state.embedding_model_name,
        "embedding_backend": state.embedding_manager.backend_info,
        "ocr_backend": state.processor.ocr_processor.backend_name,
        "chunk_size": state.chunk_size,
        "chunk_overlap": state.chunk_overlap,
        "rag_top_k": state.rag_top_k,
        "rag_min_similarity": state.rag_min_similarity,
        "max_file_size_mb": settings.max_file_size_mb,
        "database_url": "sqlite:///data/researchmind.db" if settings.database_url.startswith("sqlite") else "configured",
        "vector_stats": state.vector_store.stats(),
        "models": [asdict(spec) for spec in MODEL_REGISTRY.values()],
        "embedding_models": EMBEDDING_MODELS,
        "summary_styles": SUMMARY_STYLES,
        "legacy_summary_styles": LEGACY_SUMMARY_STYLES,
        "predefined_papers": PREDEFINED_PAPERS,
        "assistant_modes": list(ASSISTANT_MODES.keys()),
    }


@app.post("/api/settings")
def update_app_settings(req: UpdateSettingsRequest) -> Dict[str, Any]:
    if req.hf_api_token is not None and req.hf_api_token.strip():
        state.llm.set_api_token(req.hf_api_token.strip())
    if req.active_model:
        state.active_model = req.active_model
    if req.temperature is not None:
        state.temperature = max(0.05, min(1.0, req.temperature))
    if req.max_new_tokens is not None:
        state.max_new_tokens = max(128, min(4096, req.max_new_tokens))
    if req.chunk_size is not None and req.chunk_overlap is not None:
        if req.chunk_overlap >= req.chunk_size:
            raise HTTPException(status_code=400, detail="chunk_overlap must be smaller than chunk_size")
        state.chunk_size = req.chunk_size
        state.chunk_overlap = req.chunk_overlap
    if req.rag_top_k is not None:
        state.rag_top_k = max(1, min(15, req.rag_top_k))
    if req.rag_min_similarity is not None:
        state.rag_min_similarity = max(0.0, min(0.95, req.rag_min_similarity))
    if req.embedding_model:
        state.switch_embedding_model(req.embedding_model)
    return get_app_settings()
