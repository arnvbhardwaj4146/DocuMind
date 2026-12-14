export type DocumentFileType = "pdf" | "docx" | "txt" | "md";
export type DocumentStatus = "processing" | "ready" | "empty" | "error";
export type SortByField = "uploaded_at" | "name" | "file_type";
export type SortOrder = "asc" | "desc";

export interface ErrorResponse {
  detail: string;
  error_code: string;
}

export interface HealthResponse {
  status: string;
  ai_configured: boolean;
}

export interface DocumentItem {
  id: string;
  display_name: string;
  file_type: DocumentFileType;
  file_size_bytes: number;
  status: DocumentStatus;
  status_message: string | null;
  page_count: number | null;
  char_count: number;
  uploaded_at: string;
  has_summary: boolean;
}

export interface DocumentListResponse {
  items: DocumentItem[];
  total: number;
}

export interface SummaryMeta {
  summary_text: string;
  model_name: string | null;
  generated_at: string;
}

export interface DocumentDetailResponse {
  id: string;
  display_name: string;
  file_type: DocumentFileType;
  file_size_bytes: number;
  status: DocumentStatus;
  status_message: string | null;
  page_count: number | null;
  char_count: number;
  uploaded_at: string;
  summary: SummaryMeta | null;
}

export interface DeleteDocumentResponse {
  deleted: boolean;
  id: string;
}

export interface MatchOffset {
  start: number;
  end: number;
}

export interface SearchSnippet {
  chunk_uid: string;
  chunk_index: number;
  page_number: number | null;
  section_label: string | null;
  snippet: string;
  match_offsets: MatchOffset[];
  matched_terms: string[];
}

export interface SearchResultItem {
  document_id: string;
  display_name: string;
  file_type: DocumentFileType;
  uploaded_at: string;
  match_count: number;
  snippets: SearchSnippet[];
}

export interface SearchResponse {
  query: string;
  results: SearchResultItem[];
  total_documents: number;
}

export interface SummaryRequest {
  force_refresh?: boolean;
}

export interface SummaryResponse {
  document_id: string;
  display_name: string;
  summary_text: string;
  model_name: string | null;
  generated_at: string;
  cached: boolean;
}

export interface QARequest {
  question: string;
}

export interface SourceReference {
  document_id: string;
  document_name: string;
  chunk_uid: string;
  chunk_index: number;
  page_number: number | null;
  section_label: string | null;
  excerpt: string;
}

export interface QAResponse {
  document_id: string;
  document_name: string;
  question: string;
  answer: string;
  sufficient_information: boolean;
  citations: SourceReference[];
}
