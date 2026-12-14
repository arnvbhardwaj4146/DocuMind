import { useState } from "react";

import type { ListDocumentsParams } from "../services/apiClient";
import type {
  DocumentFileType,
  DocumentItem,
  DocumentStatus,
  SortByField,
  SortOrder,
} from "../types/api";
import { ErrorBanner } from "./ErrorBanner";

interface DocumentLibraryProps {
  documents: DocumentItem[];
  selectedDocumentId: string | null;
  filters: ListDocumentsParams;
  isLoading: boolean;
  deletingId: string | null;
  errorMessage: string | null;
  onFiltersChange: (next: ListDocumentsParams) => void;
  onSelectDocument: (doc: DocumentItem) => void;
  onDeleteDocument: (documentId: string) => Promise<void>;
  onRetryLoad: () => void;
}

function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

function formatDate(isoTimestamp: string): string {
  const parsed = new Date(isoTimestamp);
  return Number.isNaN(parsed.getTime()) ? isoTimestamp : parsed.toLocaleString();
}

export function DocumentLibrary({
  documents,
  selectedDocumentId,
  filters,
  isLoading,
  deletingId,
  errorMessage,
  onFiltersChange,
  onSelectDocument,
  onDeleteDocument,
  onRetryLoad,
}: DocumentLibraryProps) {
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null);

  async function handleConfirmDelete(documentId: string) {
    setConfirmDeleteId(null);
    await onDeleteDocument(documentId);
  }

  return (
    <section className="panel" aria-labelledby="library-heading">
      <div className="panel__header">
        <div>
          <h2 id="library-heading" className="panel__title">
            Document Library ({documents.length})
          </h2>
          <p className="panel__subtitle">
            Click any document or choose Open to summarize, search inside, or ask questions.
          </p>
        </div>
      </div>

      <div className="library-controls" role="region" aria-label="Library sorting and filters">
        <label className="control-field">
          <span>Filter name</span>
          <input
            type="search"
            value={filters.nameFilter ?? ""}
            placeholder="Filter by filename..."
            onChange={(e) => onFiltersChange({ ...filters, nameFilter: e.target.value })}
          />
        </label>

        <label className="control-field">
          <span>Type</span>
          <select
            value={filters.fileType ?? ""}
            onChange={(e) =>
              onFiltersChange({
                ...filters,
                fileType: e.target.value as DocumentFileType | "",
              })
            }
          >
            <option value="">All types</option>
            <option value="pdf">PDF</option>
            <option value="docx">DOCX</option>
            <option value="txt">TXT</option>
            <option value="md">MD</option>
          </select>
        </label>

        <label className="control-field">
          <span>Status</span>
          <select
            value={filters.status ?? ""}
            onChange={(e) =>
              onFiltersChange({
                ...filters,
                status: e.target.value as DocumentStatus | "",
              })
            }
          >
            <option value="">All statuses</option>
            <option value="ready">Ready</option>
            <option value="empty">Empty</option>
            <option value="error">Error</option>
          </select>
        </label>

        <label className="control-field">
          <span>Sort by</span>
          <select
            value={filters.sortBy ?? "uploaded_at"}
            onChange={(e) =>
              onFiltersChange({ ...filters, sortBy: e.target.value as SortByField })
            }
          >
            <option value="uploaded_at">Upload date</option>
            <option value="name">Name</option>
            <option value="file_type">File type</option>
          </select>
        </label>

        <label className="control-field">
          <span>Order</span>
          <select
            value={filters.sortOrder ?? "desc"}
            onChange={(e) =>
              onFiltersChange({ ...filters, sortOrder: e.target.value as SortOrder })
            }
          >
            <option value="desc">Descending</option>
            <option value="asc">Ascending</option>
          </select>
        </label>
      </div>

      {errorMessage ? <ErrorBanner message={errorMessage} onRetry={onRetryLoad} /> : null}

      {isLoading ? (
        <p className="status-note" role="status">
          Loading document library...
        </p>
      ) : documents.length === 0 ? (
        <div className="empty-box">
          <p className="empty-state">
            No documents match your library view. Upload a PDF, DOCX, TXT, or MD file to get
            started.
          </p>
        </div>
      ) : (
        <ul className="doc-list">
          {documents.map((doc) => {
            const isSelected = doc.id === selectedDocumentId;
            const isDeleting = doc.id === deletingId;
            const isConfirming = doc.id === confirmDeleteId;
            return (
              <li
                key={doc.id}
                className={`doc-card ${isSelected ? "doc-card--selected" : ""}`}
              >
                <button
                  type="button"
                  className="doc-card__select"
                  aria-pressed={isSelected}
                  onClick={() => onSelectDocument(doc)}
                >
                  <div className="doc-card__top">
                    <span className="doc-card__name">{doc.display_name}</span>
                    <span className={`badge badge--${doc.status}`}>{doc.status}</span>
                  </div>
                  <div className="doc-card__meta">
                    <span className="badge badge--type">{doc.file_type.toUpperCase()}</span>
                    <span>{formatFileSize(doc.file_size_bytes)}</span>
                    <span>{formatDate(doc.uploaded_at)}</span>
                    {doc.has_summary ? <span>Summary saved</span> : null}
                  </div>
                  {doc.status_message ? (
                    <p className="doc-card__notice">{doc.status_message}</p>
                  ) : null}
                </button>

                <div className="doc-card__actions">
                  <button
                    type="button"
                    className="btn"
                    disabled={isDeleting}
                    aria-label={`Open ${doc.display_name}`}
                    onClick={() => onSelectDocument(doc)}
                  >
                    Open
                  </button>

                  {isConfirming ? (
                    <>
                      <button
                        type="button"
                        className="btn btn--danger"
                        disabled={isDeleting}
                        onClick={() => void handleConfirmDelete(doc.id)}
                      >
                        {isDeleting ? "Deleting..." : "Confirm Delete"}
                      </button>
                      <button
                        type="button"
                        className="btn btn--secondary"
                        disabled={isDeleting}
                        onClick={() => setConfirmDeleteId(null)}
                      >
                        Cancel
                      </button>
                    </>
                  ) : (
                    <button
                      type="button"
                      className="btn btn--secondary"
                      disabled={isDeleting}
                      aria-label={`Delete ${doc.display_name}`}
                      onClick={() => setConfirmDeleteId(doc.id)}
                    >
                      Delete
                    </button>
                  )}
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
