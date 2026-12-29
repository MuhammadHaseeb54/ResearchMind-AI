import type {
  AppSettingsResponse,
  AssistantResponse,
  ChatMessage,
  ChatSession,
  ComparisonResult,
  DashboardResponse,
  DocumentPage,
  ExportedReportRecord,
  ExtractedPaperInfo,
  GapAnalysisReport,
  ResearchDocument,
  SavedSummary,
  StructuredSummary,
} from "./types";

const _envApiBase = (process.env.NEXT_PUBLIC_API_URL || "").trim().replace(/\/$/, "");
export const API_BASE =
  _envApiBase || (process.env.NODE_ENV === "development" ? "http://127.0.0.1:8000" : "");

export class ApiError extends Error {
  status: number;
  constructor(message: string, status = 500) {
    super(message);
    this.status = status;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const url = `${API_BASE}${path}`;
  let res: Response;
  try {
    res = await fetch(url, {
      ...init,
      headers: {
        ...(init?.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
        ...(init?.headers || {}),
      },
      cache: "no-store",
    });
  } catch {
    const target = API_BASE || "same-origin /api";
    throw new ApiError(
      `Cannot reach ResearchMind Python API at ${target}. Ensure the backend service is running and reachable.`,
      0
    );
  }

  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      if (data?.detail) detail = String(data.detail);
    } catch {
      // keep default message
    }
    throw new ApiError(detail, res.status);
  }
  return (await res.json()) as T;
}

export const api = {
  getHealth: () =>
    request<{
      status: string;
      has_hf_token: boolean;
      active_model: string;
      embedding_backend: string;
      ocr_backend: string;
    }>("/api/health"),

  getDashboard: () => request<DashboardResponse>("/api/dashboard"),

  listDocuments: (q = "") =>
    request<{ documents: ResearchDocument[] }>(
      `/api/documents${q ? `?q=${encodeURIComponent(q)}` : ""}`
    ),

  getDocument: (id: number) =>
    request<{ document: ResearchDocument; pages: DocumentPage[] }>(`/api/documents/${id}`),

  getPageImageUrl: (docId: number, pageNumber: number) =>
    `${API_BASE}/api/documents/${docId}/page/${pageNumber}/image`,

  uploadDocuments: (files: File[], enableOcr = true, autoIndex = true) => {
    const fd = new FormData();
    files.forEach((f) => fd.append("files", f));
    fd.append("enable_ocr", String(enableOcr));
    fd.append("auto_index", String(autoIndex));
    return request<{
      results: {
        filename: string;
        success: boolean;
        is_duplicate: boolean;
        ocr_pages_processed: number;
        chunks_indexed: number;
        error: string;
        message: string;
        document: ResearchDocument | null;
      }[];
    }>("/api/documents/upload", { method: "POST", body: fd });
  },

  reindexDocument: (docId: number) =>
    request<{ document_id: number; chunks_indexed: number }>(`/api/documents/${docId}/reindex`, {
      method: "POST",
    }),

  reindexAllDocuments: () =>
    request<{ total_chunks_indexed: number }>("/api/documents/reindex-all", {
      method: "POST",
    }),

  deleteDocument: (docId: number) =>
    request<{ deleted: boolean; document_id: number }>(`/api/documents/${docId}`, {
      method: "DELETE",
    }),

  summarizeDocument: (document_id: number, summary_type: string, model_name?: string) =>
    request<{
      summary_id: number | null;
      structured: StructuredSummary;
      rendered_markdown: string;
      model_name: string;
    }>("/api/summarize/document", {
      method: "POST",
      body: JSON.stringify({ document_id, summary_type, model_name }),
    }),

  summarizeByTitle: (paper_title: string, style: string, model_name?: string) =>
    request<{
      paper_title: string;
      style: string;
      model_name: string;
      rendered_markdown: string;
      used_fallback: boolean;
      fallback_note: string;
    }>("/api/summarize/title", {
      method: "POST",
      body: JSON.stringify({ paper_title, style, model_name }),
    }),

  listSummaries: (documentId?: number) =>
    request<{ summaries: SavedSummary[] }>(
      `/api/summaries${documentId ? `?document_id=${documentId}` : ""}`
    ),

  updateSummary: (summaryId: number, rendered_markdown: string) =>
    request<{ summary: SavedSummary }>(`/api/summaries/${summaryId}`, {
      method: "PATCH",
      body: JSON.stringify({ rendered_markdown }),
    }),

  listChatSessions: () => request<{ sessions: ChatSession[] }>("/api/chat/sessions"),

  createChatSession: (title: string, document_ids: number[], model_name?: string) =>
    request<{ session: ChatSession }>("/api/chat/sessions", {
      method: "POST",
      body: JSON.stringify({ title, document_ids, model_name }),
    }),

  deleteChatSession: (sessionId: number) =>
    request<{ deleted: boolean }>(`/api/chat/sessions/${sessionId}`, { method: "DELETE" }),

  getChatMessages: (sessionId: number) =>
    request<{ messages: ChatMessage[] }>(`/api/chat/sessions/${sessionId}/messages`),

  askChat: (
    sessionId: number,
    payload: {
      question: string;
      document_ids?: number[];
      model_name?: string;
      top_k?: number;
      min_similarity?: number;
    }
  ) =>
    request<{ user_message: ChatMessage; assistant_message: ChatMessage }>(
      `/api/chat/sessions/${sessionId}/ask`,
      { method: "POST", body: JSON.stringify(payload) }
    ),

  comparePapers: (document_ids: number[], model_name?: string) =>
    request<{ comparison: ComparisonResult }>("/api/compare", {
      method: "POST",
      body: JSON.stringify({ document_ids, model_name }),
    }),

  listComparisons: () =>
    request<{
      comparisons: {
        id: number;
        title: string;
        document_ids: number[];
        model_name: string;
        result: ComparisonResult;
        created_at: string;
      }[];
    }>("/api/comparisons"),

  analyzeGaps: (document_ids: number[], model_name?: string) =>
    request<{ report: GapAnalysisReport }>("/api/gaps", {
      method: "POST",
      body: JSON.stringify({ document_ids, model_name }),
    }),

  listGaps: () =>
    request<{
      analyses: {
        id: number;
        title: string;
        document_ids: number[];
        model_name: string;
        result: GapAnalysisReport;
        created_at: string;
      }[];
    }>("/api/gaps"),

  extractInfo: (document_id: number, model_name?: string) =>
    request<{ extraction: ExtractedPaperInfo }>("/api/extract", {
      method: "POST",
      body: JSON.stringify({ document_id, model_name }),
    }),

  listExtractions: () =>
    request<{
      extractions: {
        id: number;
        document_id: number;
        model_name: string;
        result: ExtractedPaperInfo;
        created_at: string;
      }[];
    }>("/api/extractions"),

  runAssistant: (payload: {
    mode: string;
    user_input: string;
    document_ids?: number[];
    model_name?: string;
    top_k?: number;
  }) =>
    request<{ response: AssistantResponse }>("/api/assistant", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  generateReport: (payload: {
    document_id: number;
    report_format: string;
    summary_id?: number;
    include_gap?: boolean;
    include_comparison?: boolean;
  }) =>
    request<{ report: ExportedReportRecord }>("/api/reports/generate", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  listReports: () => request<{ reports: ExportedReportRecord[] }>("/api/reports"),

  getReportDownloadUrl: (reportId: number) => `${API_BASE}/api/reports/${reportId}/download`,

  getSettings: () => request<AppSettingsResponse>("/api/settings"),

  updateSettings: (payload: {
    hf_api_token?: string;
    active_model?: string;
    temperature?: number;
    max_new_tokens?: number;
    embedding_model?: string;
    chunk_size?: number;
    chunk_overlap?: number;
    rag_top_k?: number;
    rag_min_similarity?: number;
  }) =>
    request<AppSettingsResponse>("/api/settings", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
};
