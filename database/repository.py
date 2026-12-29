"""Repository layer for clean database CRUD and analytics queries."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from sqlalchemy import desc, func, select

from database.db import get_session, init_db
from database.models import (
    ActivityLog,
    ChatMessage,
    ChatSession,
    Document,
    DocumentPage,
    ExportedReport,
    ExtractedInfo,
    GapAnalysis,
    PaperComparison,
    Summary,
)


class ResearchRepository:
    """High-level data access layer over SQLAlchemy."""

    def __init__(self, database_url: Optional[str] = None) -> None:
        self.database_url = database_url
        init_db(self.database_url)

    # ------------------------------------------------------------------
    # Documents & Pages
    # ------------------------------------------------------------------
    def get_document_by_hash(self, file_hash: str) -> Optional[Document]:
        with get_session(self.database_url) as session:
            stmt = select(Document).where(Document.file_hash == file_hash)
            return session.execute(stmt).scalar_one_or_none()

    def get_document(self, document_id: int) -> Optional[Document]:
        with get_session(self.database_url) as session:
            return session.get(Document, document_id)

    def list_documents(self, search_query: str = "") -> List[Document]:
        with get_session(self.database_url) as session:
            stmt = select(Document).order_by(desc(Document.created_at))
            docs = list(session.execute(stmt).scalars().all())
            if search_query.strip():
                q = search_query.strip().lower()
                docs = [
                    d
                    for d in docs
                    if q in (d.title or "").lower()
                    or q in (d.filename or "").lower()
                    or q in (d.authors or "").lower()
                    or q in (d.keywords or "").lower()
                ]
            return docs

    def get_document_pages(self, document_id: int) -> List[DocumentPage]:
        with get_session(self.database_url) as session:
            stmt = (
                select(DocumentPage)
                .where(DocumentPage.document_id == document_id)
                .order_by(DocumentPage.page_number)
            )
            return list(session.execute(stmt).scalars().all())

    def create_document(
        self,
        *,
        file_hash: str,
        filename: str,
        stored_path: str,
        file_size_bytes: int,
        title: str,
        authors: str,
        publication_year: str,
        abstract: str,
        keywords: str,
        sections: List[Dict[str, Any]],
        pdf_metadata: Dict[str, Any],
        pages: List[Dict[str, Any]],
        processing_time_sec: float = 0.0,
    ) -> Document:
        word_count = sum(len((p.get("text") or "").split()) for p in pages)
        char_count = sum(len(p.get("text") or "") for p in pages)
        ocr_pages_count = sum(1 for p in pages if p.get("used_ocr"))

        with get_session(self.database_url) as session:
            doc = Document(
                file_hash=file_hash,
                filename=filename,
                stored_path=stored_path,
                file_size_bytes=file_size_bytes,
                title=title or filename,
                authors=authors,
                publication_year=publication_year,
                abstract=abstract,
                keywords=keywords,
                sections_json=json.dumps(sections, ensure_ascii=False),
                pdf_metadata_json=json.dumps(pdf_metadata, ensure_ascii=False),
                page_count=len(pages),
                word_count=word_count,
                char_count=char_count,
                ocr_pages_count=ocr_pages_count,
                processing_status="processed",
                processing_time_sec=processing_time_sec,
            )
            session.add(doc)
            session.flush()

            for page_data in pages:
                page = DocumentPage(
                    document_id=doc.id,
                    page_number=int(page_data["page_number"]),
                    text=page_data.get("text", ""),
                    char_count=len(page_data.get("text", "")),
                    used_ocr=bool(page_data.get("used_ocr", False)),
                    section_heading=str(page_data.get("section_heading", ""))[:255],
                )
                session.add(page)

            session.add(
                ActivityLog(
                    action_type="upload",
                    description=f"Uploaded and processed '{doc.title}' ({doc.page_count} pages)",
                    document_id=doc.id,
                    metadata_json=json.dumps({"filename": filename, "ocr_pages": ocr_pages_count}),
                )
            )
            session.flush()
            session.refresh(doc)
            return doc

    def mark_document_indexed(self, document_id: int, chunk_count: int) -> None:
        with get_session(self.database_url) as session:
            doc = session.get(Document, document_id)
            if doc:
                doc.chunk_count = chunk_count
                doc.is_indexed = chunk_count > 0
                doc.processing_status = "indexed" if chunk_count > 0 else "processed"

    def delete_document(self, document_id: int, remove_file: bool = True) -> bool:
        with get_session(self.database_url) as session:
            doc = session.get(Document, document_id)
            if not doc:
                return False
            stored_path = doc.stored_path
            title = doc.title
            session.delete(doc)
            session.add(
                ActivityLog(
                    action_type="delete",
                    description=f"Deleted document '{title}'",
                    document_id=document_id,
                )
            )

        if remove_file and stored_path:
            path = Path(stored_path)
            if path.exists() and path.is_file():
                try:
                    path.unlink()
                except OSError:
                    pass
        return True

    # ------------------------------------------------------------------
    # Summaries
    # ------------------------------------------------------------------
    def save_summary(
        self,
        *,
        document_id: Optional[int],
        paper_title: str,
        summary_type: str,
        model_name: str,
        is_grounded: bool,
        structured_data: Dict[str, Any],
        rendered_markdown: str,
        processing_time_sec: float = 0.0,
    ) -> Summary:
        with get_session(self.database_url) as session:
            summary = Summary(
                document_id=document_id,
                paper_title=paper_title,
                summary_type=summary_type,
                model_name=model_name,
                is_grounded=is_grounded,
                structured_json=json.dumps(structured_data, ensure_ascii=False),
                rendered_markdown=rendered_markdown,
                processing_time_sec=processing_time_sec,
            )
            session.add(summary)
            session.add(
                ActivityLog(
                    action_type="summary",
                    description=f"Generated {summary_type} for '{paper_title}' ({model_name})",
                    document_id=document_id,
                )
            )
            session.flush()
            session.refresh(summary)
            return summary

    def update_summary_markdown(self, summary_id: int, rendered_markdown: str) -> Optional[Summary]:
        with get_session(self.database_url) as session:
            summary = session.get(Summary, summary_id)
            if not summary:
                return None
            summary.rendered_markdown = rendered_markdown
            session.flush()
            session.refresh(summary)
            return summary

    def list_summaries(self, document_id: Optional[int] = None, limit: int = 50) -> List[Summary]:
        with get_session(self.database_url) as session:
            stmt = select(Summary).order_by(desc(Summary.created_at)).limit(limit)
            if document_id is not None:
                stmt = stmt.where(Summary.document_id == document_id)
            return list(session.execute(stmt).scalars().all())

    # ------------------------------------------------------------------
    # Chat Sessions & Messages
    # ------------------------------------------------------------------
    def create_chat_session(
        self, title: str, document_ids: List[int], model_name: str
    ) -> ChatSession:
        with get_session(self.database_url) as session:
            chat_session = ChatSession(
                title=title,
                document_ids_json=json.dumps(document_ids),
                model_name=model_name,
            )
            session.add(chat_session)
            session.flush()
            session.refresh(chat_session)
            return chat_session

    def list_chat_sessions(self, limit: int = 50) -> List[ChatSession]:
        with get_session(self.database_url) as session:
            stmt = select(ChatSession).order_by(desc(ChatSession.updated_at)).limit(limit)
            return list(session.execute(stmt).scalars().all())

    def get_chat_messages(self, session_id: int) -> List[ChatMessage]:
        with get_session(self.database_url) as session:
            stmt = (
                select(ChatMessage)
                .where(ChatMessage.session_id == session_id)
                .order_by(ChatMessage.created_at, ChatMessage.id)
            )
            return list(session.execute(stmt).scalars().all())

    def add_chat_message(
        self,
        *,
        session_id: int,
        role: str,
        content: str,
        citations: Optional[List[Dict[str, Any]]] = None,
        model_name: str = "",
        grounded: bool = True,
    ) -> ChatMessage:
        with get_session(self.database_url) as session:
            msg = ChatMessage(
                session_id=session_id,
                role=role,
                content=content,
                citations_json=json.dumps(citations or [], ensure_ascii=False),
                model_name=model_name,
                grounded=grounded,
            )
            session.add(msg)
            chat_sess = session.get(ChatSession, session_id)
            if chat_sess:
                chat_sess.updated_at = datetime.now(timezone.utc)
            if role == "assistant":
                session.add(
                    ActivityLog(
                        action_type="chat",
                        description=f"Answered RAG query in session #{session_id}",
                    )
                )
            session.flush()
            session.refresh(msg)
            return msg

    def delete_chat_session(self, session_id: int) -> bool:
        with get_session(self.database_url) as session:
            sess = session.get(ChatSession, session_id)
            if not sess:
                return False
            session.delete(sess)
            return True

    # ------------------------------------------------------------------
    # Paper Comparisons, Gap Analyses, Extractions, Exports
    # ------------------------------------------------------------------
    def save_comparison(
        self,
        *,
        title: str,
        document_ids: List[int],
        model_name: str,
        result_data: Dict[str, Any],
    ) -> PaperComparison:
        with get_session(self.database_url) as session:
            comp = PaperComparison(
                title=title,
                document_ids_json=json.dumps(document_ids),
                model_name=model_name,
                result_json=json.dumps(result_data, ensure_ascii=False),
            )
            session.add(comp)
            session.add(
                ActivityLog(
                    action_type="comparison",
                    description=f"Compared {len(document_ids)} papers: {title}",
                )
            )
            session.flush()
            session.refresh(comp)
            return comp

    def list_comparisons(self, limit: int = 30) -> List[PaperComparison]:
        with get_session(self.database_url) as session:
            stmt = select(PaperComparison).order_by(desc(PaperComparison.created_at)).limit(limit)
            return list(session.execute(stmt).scalars().all())

    def save_gap_analysis(
        self,
        *,
        title: str,
        document_ids: List[int],
        model_name: str,
        result_data: Dict[str, Any],
    ) -> GapAnalysis:
        with get_session(self.database_url) as session:
            gap = GapAnalysis(
                title=title,
                document_ids_json=json.dumps(document_ids),
                model_name=model_name,
                result_json=json.dumps(result_data, ensure_ascii=False),
            )
            session.add(gap)
            session.add(
                ActivityLog(
                    action_type="gap_analysis",
                    description=f"Ran research gap analysis across {len(document_ids)} paper(s)",
                )
            )
            session.flush()
            session.refresh(gap)
            return gap

    def list_gap_analyses(self, limit: int = 30) -> List[GapAnalysis]:
        with get_session(self.database_url) as session:
            stmt = select(GapAnalysis).order_by(desc(GapAnalysis.created_at)).limit(limit)
            return list(session.execute(stmt).scalars().all())

    def save_extracted_info(
        self, *, document_id: int, model_name: str, result_data: Dict[str, Any]
    ) -> ExtractedInfo:
        with get_session(self.database_url) as session:
            item = ExtractedInfo(
                document_id=document_id,
                model_name=model_name,
                result_json=json.dumps(result_data, ensure_ascii=False),
            )
            session.add(item)
            session.add(
                ActivityLog(
                    action_type="extraction",
                    description=f"Extracted structured metadata & results for document #{document_id}",
                    document_id=document_id,
                )
            )
            session.flush()
            session.refresh(item)
            return item

    def list_extracted_info(
        self, document_id: Optional[int] = None, limit: int = 30
    ) -> List[ExtractedInfo]:
        with get_session(self.database_url) as session:
            stmt = select(ExtractedInfo).order_by(desc(ExtractedInfo.created_at)).limit(limit)
            if document_id is not None:
                stmt = stmt.where(ExtractedInfo.document_id == document_id)
            return list(session.execute(stmt).scalars().all())

    def save_exported_report(
        self,
        *,
        title: str,
        report_format: str,
        file_path: str,
        document_ids: List[int],
    ) -> ExportedReport:
        with get_session(self.database_url) as session:
            rep = ExportedReport(
                title=title,
                report_format=report_format.lower(),
                file_path=file_path,
                document_ids_json=json.dumps(document_ids),
            )
            session.add(rep)
            session.add(
                ActivityLog(
                    action_type="export",
                    description=f"Exported {report_format.upper()} report '{title}'",
                )
            )
            session.flush()
            session.refresh(rep)
            return rep

    def list_exported_reports(self, limit: int = 50) -> List[ExportedReport]:
        with get_session(self.database_url) as session:
            stmt = select(ExportedReport).order_by(desc(ExportedReport.created_at)).limit(limit)
            return list(session.execute(stmt).scalars().all())

    # ------------------------------------------------------------------
    # Dashboard Analytics (100% real data from SQLite, never fabricated)
    # ------------------------------------------------------------------
    def get_dashboard_stats(self) -> Dict[str, Any]:
        with get_session(self.database_url) as session:
            total_docs = session.scalar(select(func.count(Document.id))) or 0
            indexed_docs = (
                session.scalar(select(func.count(Document.id)).where(Document.is_indexed.is_(True)))
                or 0
            )
            total_pages = session.scalar(select(func.coalesce(func.sum(Document.page_count), 0))) or 0
            total_chunks = session.scalar(select(func.coalesce(func.sum(Document.chunk_count), 0))) or 0
            total_ocr_pages = (
                session.scalar(select(func.coalesce(func.sum(Document.ocr_pages_count), 0))) or 0
            )
            total_summaries = session.scalar(select(func.count(Summary.id))) or 0
            total_chats = session.scalar(select(func.count(ChatSession.id))) or 0
            total_messages = session.scalar(select(func.count(ChatMessage.id))) or 0
            total_comparisons = session.scalar(select(func.count(PaperComparison.id))) or 0
            total_gaps = session.scalar(select(func.count(GapAnalysis.id))) or 0
            total_extractions = session.scalar(select(func.count(ExtractedInfo.id))) or 0
            total_exports = session.scalar(select(func.count(ExportedReport.id))) or 0

            activities = list(
                session.execute(
                    select(ActivityLog).order_by(desc(ActivityLog.created_at)).limit(25)
                ).scalars().all()
            )

            total_analyses = (
                total_summaries + total_comparisons + total_gaps + total_extractions + total_chats
            )

            return {
                "total_documents": int(total_docs),
                "indexed_documents": int(indexed_docs),
                "total_pages": int(total_pages),
                "total_chunks": int(total_chunks),
                "total_ocr_pages": int(total_ocr_pages),
                "total_summaries": int(total_summaries),
                "total_chat_sessions": int(total_chats),
                "total_chat_messages": int(total_messages),
                "total_comparisons": int(total_comparisons),
                "total_gap_analyses": int(total_gaps),
                "total_extractions": int(total_extractions),
                "total_exports": int(total_exports),
                "total_analyses": int(total_analyses),
                "recent_activities": [
                    {
                        "action_type": a.action_type,
                        "description": a.description,
                        "created_at": a.created_at.isoformat() if a.created_at else "",
                    }
                    for a in activities
                ],
            }
