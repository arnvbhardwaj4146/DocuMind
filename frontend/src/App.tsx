import { useCallback, useEffect, useState } from "react";

import { DocumentLibrary } from "./components/DocumentLibrary";
import { QAPanel } from "./components/QAPanel";
import { SearchPanel } from "./components/SearchPanel";
import { SummaryPanel } from "./components/SummaryPanel";
import { UploadDropzone } from "./components/UploadDropzone";
import {
  ApiError,
  deleteDocument,
  getHealth,
  listDocuments,
  type ListDocumentsParams,
} from "./services/apiClient";
import type { DocumentItem } from "./types/api";

export function App() {
  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [lastDeletedId, setLastDeletedId] = useState<string | null>(null);
  const [aiConfigured, setAiConfigured] = useState<boolean | null>(null);
  const [filters, setFilters] = useState<ListDocumentsParams>({
    sortBy: "uploaded_at",
    sortOrder: "desc",
  });
  const [isLoading, setIsLoading] = useState(true);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const fetchLibrary = useCallback(async () => {
    setIsLoading(true);
    setErrorMessage(null);
    try {
      const response = await listDocuments(filters);
      setDocuments(response.items);
    } catch (err) {
      setErrorMessage(
        err instanceof ApiError ? err.message : "Failed to load document library.",
      );
    } finally {
      setIsLoading(false);
    }
  }, [filters]);

  useEffect(() => {
    void fetchLibrary();
  }, [fetchLibrary]);

  useEffect(() => {
    void getHealth()
      .then((health) => setAiConfigured(health.ai_configured))
      .catch(() => setAiConfigured(null));
  }, []);

  async function handleDelete(documentId: string) {
    setDeletingId(documentId);
    setErrorMessage(null);
    try {
      await deleteDocument(documentId);
      setLastDeletedId(documentId);
      if (selectedId === documentId) {
        setSelectedId(null);
      }
      await fetchLibrary();
    } catch (err) {
      setErrorMessage(err instanceof ApiError ? err.message : "Failed to delete document.");
    } finally {
      setDeletingId(null);
    }
  }

  const selectedDocument = documents.find((doc) => doc.id === selectedId) ?? null;

  return (
    <div className="app-shell">
      <header className="app-header">
        <div>
          <h1 className="app-header__title">DocuMind</h1>
          <p className="app-header__subtitle">
            Upload, search, summarize, and ask grounded questions about your documents.
          </p>
        </div>
        {aiConfigured === false ? (
          <p className="status-note" role="status">
            AI key not configured — upload, library, and keyword search remain active.
          </p>
        ) : null}
      </header>

      <main className="workspace-grid">
        <div className="workspace-column">
          <UploadDropzone
            onUploaded={(created) => {
              setSelectedId(created.id);
              void fetchLibrary();
            }}
          />
          <DocumentLibrary
            documents={documents}
            selectedDocumentId={selectedId}
            filters={filters}
            isLoading={isLoading}
            deletingId={deletingId}
            errorMessage={errorMessage}
            onFiltersChange={setFilters}
            onSelectDocument={(doc) => setSelectedId(doc.id)}
            onDeleteDocument={handleDelete}
            onRetryLoad={() => void fetchLibrary()}
          />
        </div>

        <div className="workspace-column">
          <SearchPanel
            hasDocuments={documents.length > 0}
            selectedDocumentId={selectedId}
            lastDeletedId={lastDeletedId}
            onSelectDocument={(docId) => setSelectedId(docId)}
          />
          <SummaryPanel
            selectedDocument={selectedDocument}
            onSummaryGenerated={(docId) =>
              setDocuments((prev) =>
                prev.map((doc) => (doc.id === docId ? { ...doc, has_summary: true } : doc)),
              )
            }
          />
          <QAPanel selectedDocument={selectedDocument} />
        </div>
      </main>
    </div>
  );
}

export default App;
