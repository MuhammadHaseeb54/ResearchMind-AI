export interface SectionInfo {
  heading: string;
  start_page: number;
  end_page: number;
}

export interface ResearchDocument {
  id: number;
  file_hash: string;
  filename: string;
  file_size_bytes: number;
  title: string;
  authors: string;
  publication_year: string;
  abstract: string;
  keywords: string;
  sections: SectionInfo[];
  page_count: number;
  word_count: number;
  char_count: number;
  ocr_pages_count: number;
  chunk_count: number;
  is_indexed: boolean;
  processing_status: string;
  processing_time_sec: number;
  created_at: string;
}

export interface DocumentPage {
  page_number: number;
  text: string;
  char_count: number;
  used_ocr: boolean;
  section_heading: string;
}

export interface Citation {
  document_id: number;
  filename: string;
  paper_title: string;
  page_number: number;
  section_heading: string;
  excerpt: string;
  score: number;
}

export interface StructuredSummary {
  paper_title: string;
  summary_type: string;
  executive_overview: string;
  research_problem: string;
  research_objectives: string;
  main_contributions: string[];
  research_methodology: string;
  algorithms_and_models: string[];
  dataset_information: string;
  experimental_setup: string;
  evaluation_metrics: string[];
  important_results: string;
  limitations: string[];
  future_research_directions: string[];
  overall_significance: string;
  section_summaries: { heading: string; page_range: string; summary: string }[];
  supporting_pages: number[];
  used_fallback: boolean;
  fallback_note: string;
}

export interface SavedSummary {
  id: number;
  document_id: number | null;
  paper_title: string;
  summary_type: string;
  model_name: string;
  is_grounded: boolean;
  structured: Partial<StructuredSummary>;
  rendered_markdown: string;
  processing_time_sec: number;
  created_at: string;
}

export interface ChatSession {
  id: number;
  title: string;
  document_ids: number[];
  model_name: string;
  created_at: string;
  updated_at: string;
}

export interface ChatMessage {
  id: number;
  session_id?: number;
  role: "user" | "assistant";
  content: string;
  citations: Citation[];
  model_name?: string;
  grounded?: boolean;
  used_fallback?: boolean;
  fallback_note?: string;
  created_at: string;
}

export interface PaperProfile {
  document_id: number;
  paper_title: string;
  filename: string;
  research_problem: string;
  objectives: string;
  methodology: string;
  algorithms: string;
  models: string;
  datasets: string;
  experimental_setup: string;
  evaluation_metrics: string;
  results: string;
  contributions: string;
  limitations: string;
  future_work: string;
  supporting_pages: number[];
}

export interface ComparisonResult {
  paper_titles: string[];
  extracted_profiles: PaperProfile[];
  comparison_table: { dimension: string; values_by_paper: Record<string, string> }[];
  similarities: string[];
  differences: string[];
  strengths_and_weaknesses: Record<string, { strengths: string[]; weaknesses: string[] }>;
  methodological_comparison: string;
  research_insights: string[];
  model_name: string;
  used_fallback: boolean;
  fallback_note: string;
}

export interface DocumentedLimitation {
  paper_title: string;
  document_id: number;
  page_numbers: number[];
  statement: string;
  category: string;
}

export interface GapAnalysisReport {
  analyzed_papers: string[];
  scope_disclaimer: string;
  explicit_limitations: DocumentedLimitation[];
  explicit_future_work: DocumentedLimitation[];
  recurring_limitations: string[];
  methodological_divergences: string[];
  underexplored_areas_in_collection: string[];
  suggested_research_directions: string[];
  potential_research_questions: string[];
  model_name: string;
  used_fallback: boolean;
  fallback_note: string;
}

export interface ExtractedPaperInfo {
  paper_title: string;
  authors: string[];
  publication_year: string;
  abstract: string;
  keywords: string[];
  research_objectives: string[];
  methodology: string;
  dataset_names: string[];
  dataset_sizes: Record<string, string>;
  algorithms: string[];
  model_architectures: string[];
  evaluation_metrics: string[];
  experimental_results: string[];
  limitations: string[];
  future_work: string[];
  references: string[];
  source_pages: Record<string, number[]>;
  used_fallback: boolean;
  fallback_note: string;
}

export interface AssistantResponse {
  mode: string;
  query: string;
  document_grounded_answer: string;
  general_ai_explanation: string;
  citations: Citation[];
  is_document_grounded: boolean;
  model_name: string;
  used_fallback: boolean;
  fallback_note: string;
}

export interface ExportedReportRecord {
  id: number;
  title: string;
  report_format: string;
  filename: string;
  exists?: boolean;
  preview_markdown?: string;
  created_at: string;
}

export interface ModelSpec {
  display_name: string;
  repo_id: string;
  is_chat: boolean;
  description: string;
  is_legacy_original: boolean;
  max_context_chars: number;
}

export interface AppSettingsResponse {
  has_hf_token: boolean;
  active_model: string;
  temperature: number;
  max_new_tokens: number;
  embedding_model: string;
  embedding_backend: string;
  ocr_backend: string;
  chunk_size: number;
  chunk_overlap: number;
  rag_top_k: number;
  rag_min_similarity: number;
  max_file_size_mb: number;
  database_url: string;
  vector_stats: {
    total_chunks: number;
    indexed_documents: number;
    dimension: number;
    embedding_model: string;
    index_file_exists: boolean;
  };
  models: ModelSpec[];
  embedding_models: Record<string, string>;
  summary_styles: string[];
  legacy_summary_styles: string[];
  predefined_papers: string[];
  assistant_modes: string[];
}

export interface DashboardResponse {
  stats: {
    total_documents: number;
    indexed_documents: number;
    total_pages: number;
    total_chunks: number;
    total_ocr_pages: number;
    total_summaries: number;
    total_chat_sessions: number;
    total_chat_messages: number;
    total_comparisons: number;
    total_gap_analyses: number;
    total_extractions: number;
    total_exports: number;
    total_analyses: number;
    recent_activities: { action_type: string; description: string; created_at: string }[];
  };
  vector_stats: AppSettingsResponse["vector_stats"];
  has_hf_token: boolean;
  active_model: string;
  embedding_backend: string;
  ocr_backend: string;
  recent_documents: ResearchDocument[];
  recent_summaries: SavedSummary[];
  recent_reports: ExportedReportRecord[];
}
