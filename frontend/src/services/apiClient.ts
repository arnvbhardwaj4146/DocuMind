import type {
  DeleteDocumentResponse,
  DocumentDetailResponse,
  DocumentFileType,
  DocumentItem,
  DocumentListResponse,
  DocumentStatus,
  ErrorResponse,
  HealthResponse,
  QARequest,
  QAResponse,
  SearchResponse,
  SortByField,
  SortOrder,
  SummaryRequest,
  SummaryResponse,
} from "../types/api";

export class ApiError extends Error {
  readonly status: number;
  readonly errorCode: string;

  constructor(message: string, status: number, errorCode = "UNKNOWN_ERROR") {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.errorCode = errorCode;
  }
}

async function parseErrorResponse(response: Response): Promise<ApiError> {
  try {
    const data = (await response.json()) as Partial<ErrorResponse>;
    const detail = data.detail || `Request failed with status ${response.status}.`;
    const code = data.error_code || "HTTP_ERROR";
    return new ApiError(detail, response.status, code);
  } catch {
    return new ApiError(`Request failed with status ${response.status}.`, response.status);
  }
}

export async function requestJson<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(url, init);
  if (!response.ok) {
    throw await parseErrorResponse(response);
  }
  return (await response.json()) as T;
}

export async function getHealth(): Promise<HealthResponse> {
  return requestJson<HealthResponse>("/api/health");
}

export interface ListDocumentsParams {
  sortBy?: SortByField;
  sortOrder?: SortOrder;
  fileType?: DocumentFileType | "";
  status?: DocumentStatus | "";
  nameFilter?: string;
}

export async function uploadDocument(file: File): Promise<DocumentItem> {
  const formData = new FormData();
  formData.append("file", file);
  return requestJson<DocumentItem>("/api/documents", {
    method: "POST",
    body: formData,
  });
}

export async function listDocuments(
  params: ListDocumentsParams = {},
): Promise<DocumentListResponse> {
  const searchParams = new URLSearchParams();
  if (params.sortBy) searchParams.set("sort_by", params.sortBy);
  if (params.sortOrder) searchParams.set("sort_order", params.sortOrder);
  if (params.fileType) searchParams.set("file_type", params.fileType);
  if (params.status) searchParams.set("status", params.status);
  if (params.nameFilter?.trim()) searchParams.set("name_filter", params.nameFilter.trim());

  const query = searchParams.toString();
  return requestJson<DocumentListResponse>(`/api/documents${query ? `?${query}` : ""}`);
}

export async function getDocumentDetail(documentId: string): Promise<DocumentDetailResponse> {
  return requestJson<DocumentDetailResponse>(`/api/documents/${encodeURIComponent(documentId)}`);
}

export async function deleteDocument(documentId: string): Promise<DeleteDocumentResponse> {
  return requestJson<DeleteDocumentResponse>(`/api/documents/${encodeURIComponent(documentId)}`, {
    method: "DELETE",
  });
}

export async function searchDocuments(query: string, limit = 20): Promise<SearchResponse> {
  const searchParams = new URLSearchParams({
    q: query,
    limit: String(limit),
  });
  return requestJson<SearchResponse>(`/api/search?${searchParams.toString()}`);
}

export async function askDocumentQuestion(
  documentId: string,
  question: string,
): Promise<QAResponse> {
  const payload: QARequest = { question };
  return requestJson<QAResponse>(`/api/documents/${encodeURIComponent(documentId)}/qa`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export async function generateDocumentSummary(
  documentId: string,
  forceRefresh = false,
): Promise<SummaryResponse> {
  const payload: SummaryRequest = { force_refresh: forceRefresh };
  return requestJson<SummaryResponse>(
    `/api/documents/${encodeURIComponent(documentId)}/summary`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    },
  );
}
