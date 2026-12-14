import { useCallback, useEffect, useState } from "react";
import { AIAssistantPage } from "./components/AIAssistantPage";
import { DocumentLibrary } from "./components/DocumentLibrary";
import { DocumentWorkspace } from "./components/DocumentWorkspace";
import { HomePage } from "./components/HomePage";
import { SearchPanel } from "./components/SearchPanel";
import { SettingsPage } from "./components/SettingsPage";
import { Sidebar, type NavSection } from "./components/Sidebar";
import {
  ApiError,
  deleteDocument,
  getHealth,
  listDocuments,
  type ListDocumentsParams,
} from "./services/apiClient";
import type { DocumentItem } from "./types/api";

const INITIAL_FILTERS: ListDocumentsParams = {
  sortBy: "uploaded_at",
  sortOrder: "desc",
  fileType: "",
  status: "",
  nameFilter: "",
};

export function App() {
  const [activeSection, setActiveSection] = useState<NavSection>("home");
  const [isWorkspaceOpen, setIsWorkspaceOpen] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const [aiConfigured, setAiConfigured] = useState<boolean | null>(null);
  const [isCheckingHealth, setIsCheckingHealth] = useState(true);
  const [healthError, setHealthError] = useState<string | null>(null);

  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [totalDocumentsCount, setTotalDocumentsCount] = useState<number>(0);
  const [filters, setFilters] = useState<ListDocumentsParams>(INITIAL_FILTERS);
  const [selectedDocumentId, setSelectedDocumentId] = useState<string | null>(null);
  const [lastDeletedId, setLastDeletedId] = useState<string | null>(null);
  const [isLoadingLibrary, setIsLoadingLibrary] = useState(true);
  const [libraryError, setLibraryError] = useState<string | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);

  const checkHealth = useCallback(async () => {
    setIsCheckingHealth(true);
    setHealthError(null);
    try {
      const health = await getHealth();
      setAiConfigured(health.ai_configured);
    } catch (err) {
      setHealthError(err instanceof ApiError ? err.message : "Could not reach DocuMind API.");
    } finally {
      setIsCheckingHealth(false);
    }
  }, []);

  useEffect(() => {
    void checkHealth();
  }, [checkHealth]);

  const loadDocuments = useCallback(async () => {
    setIsLoadingLibrary(true);
    setLibraryError(null);
    try {
      const data = await listDocuments(filters);
      setDocuments(data.items);
      const isUnfiltered = !filters.fileType && !filters.status && !filters.nameFilter?.trim();
      if (isUnfiltered) {
        setTotalDocumentsCount(data.total);
      }
      setSelectedDocumentId((prev) => {
        if (prev && data.items.some((doc) => doc.id === prev)) {
          return prev;
        }
        return data.items[0]?.id ?? null;
      });
    } catch (err) {
      const message =
        err instanceof ApiError ? err.message : "Could not load your document library.";
      setLibraryError(message);
    } finally {
      setIsLoadingLibrary(false);
    }
  }, [filters]);

  useEffect(() => {
    void loadDocuments();
  }, [loadDocuments]);

  function handleUploaded(doc: DocumentItem) {
    setDocuments((prev) => [doc, ...prev]);
    setTotalDocumentsCount((prev) => prev + 1);
    setSelectedDocumentId(doc.id);
    setLastDeletedId(null);
  }

  function handleNavigate(section: NavSection) {
    setActiveSection(section);
    setIsWorkspaceOpen(false);
    setMobileMenuOpen(false);
  }

  function handleOpenDocument(documentId: string) {
    setSelectedDocumentId(documentId);
    setActiveSection("documents");
    setIsWorkspaceOpen(true);
    setMobileMenuOpen(false);
  }

  async function handleDeleteDocument(documentId: string) {
    setDeletingId(documentId);
    setLibraryError(null);
    try {
      await deleteDocument(documentId);
      setLastDeletedId(documentId);
      setDocuments((prev) => {
        const remaining = prev.filter((item) => item.id !== documentId);
        setSelectedDocumentId((current) =>
          current === documentId ? (remaining[0]?.id ?? null) : current
        );
        return remaining;
      });
      setTotalDocumentsCount((prev) => Math.max(0, prev - 1));
      if (selectedDocumentId === documentId) {
        setIsWorkspaceOpen(false);
      }
    } catch (err) {
      const message = err instanceof ApiError ? err.message : "Failed to delete document.";
      setLibraryError(message);
    } finally {
      setDeletingId(null);
    }
  }

  function handleSummaryGenerated(documentId: string) {
    setDocuments((prev) =>
      prev.map((doc) => (doc.id === documentId ? { ...doc, has_summary: true } : doc))
    );
  }

  const selectedDocument = documents.find((doc) => doc.id === selectedDocumentId) ?? null;
  const readyDocuments = documents.filter((doc) => doc.status === "ready");
  const isAiReady = aiConfigured === true;

  return (
    <div className="saas-layout">
      <Sidebar
        activeSection={activeSection}
        documentCount={Math.max(totalDocumentsCount, documents.length)}
        aiConfigured={aiConfigured}
        mobileOpen={mobileMenuOpen}
        onToggleMobile={() => setMobileMenuOpen((prev) => !prev)}
        onNavigate={handleNavigate}
      />

      <main className="main-content" id="main-content">
        <div className="main-content__inner">
          {activeSection === "home" && (
            <HomePage
              recentDocuments={documents}
              onUploaded={handleUploaded}
              onOpenDocument={(doc) => handleOpenDocument(doc.id)}
              onNavigate={handleNavigate}
            />
          )}

          {activeSection === "documents" &&
            (isWorkspaceOpen && selectedDocument ? (
              <DocumentWorkspace
                key={selectedDocument.id}
                document={selectedDocument}
                aiConfigured={isAiReady}
                lastDeletedId={lastDeletedId}
                onBackToDocuments={() => setIsWorkspaceOpen(false)}
                onOpenSettings={() => handleNavigate("settings")}
                onSummaryGenerated={handleSummaryGenerated}
              />
            ) : (
              <div className="page-stack">
                <header className="page-header">
                  <div>
                    <h1 className="page-header__title">My Documents</h1>
                    <p className="page-header__subtitle">
                      Browse, filter, search, and open any document into its AI workspace.
                    </p>
                  </div>
                  <button
                    type="button"
                    className="btn"
                    onClick={() => handleNavigate("home")}
                  >
                    + Upload Document
                  </button>
                </header>

                <div className="documents-split">
                  <DocumentLibrary
                    documents={documents}
                    selectedDocumentId={selectedDocumentId}
                    filters={filters}
                    isLoading={isLoadingLibrary}
                    deletingId={deletingId}
                    errorMessage={libraryError}
                    onFiltersChange={setFilters}
                    onSelectDocument={(doc) => handleOpenDocument(doc.id)}
                    onDeleteDocument={handleDeleteDocument}
                    onRetryLoad={() => void loadDocuments()}
                  />

                  <SearchPanel
                    hasDocuments={documents.length > 0}
                    selectedDocumentId={selectedDocumentId}
                    lastDeletedId={lastDeletedId}
                    onSelectDocument={handleOpenDocument}
                  />
                </div>
              </div>
            ))}

          {activeSection === "assistant" && (
            <AIAssistantPage
              readyDocuments={readyDocuments}
              selectedDocument={selectedDocument}
              aiConfigured={isAiReady}
              onSelectDocumentId={(id) => setSelectedDocumentId(id)}
              onGoToDocuments={() => handleNavigate("documents")}
              onOpenSettings={() => handleNavigate("settings")}
            />
          )}

          {activeSection === "settings" && (
            <SettingsPage
              aiConfigured={aiConfigured}
              isCheckingHealth={isCheckingHealth}
              healthError={healthError}
              onRefreshHealth={() => void checkHealth()}
              onBackHome={() => handleNavigate("home")}
            />
          )}
        </div>
      </main>
    </div>
  );
}

export default App;
