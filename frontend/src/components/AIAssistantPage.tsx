import { QAPanel } from "./QAPanel";
import type { DocumentItem } from "../types/api";

interface AIAssistantPageProps {
  readyDocuments: DocumentItem[];
  selectedDocument: DocumentItem | null;
  aiConfigured: boolean;
  onSelectDocumentId: (documentId: string) => void;
  onGoToDocuments: () => void;
  onOpenSettings: () => void;
}

export function AIAssistantPage({
  readyDocuments,
  selectedDocument,
  aiConfigured,
  onSelectDocumentId,
  onGoToDocuments,
  onOpenSettings,
}: AIAssistantPageProps) {
  const effectiveDoc =
    selectedDocument && selectedDocument.status === "ready"
      ? selectedDocument
      : (readyDocuments[0] ?? null);

  return (
    <div className="page-stack">
      <header className="page-header">
        <div>
          <h1 className="page-header__title">AI Assistant</h1>
          <p className="page-header__subtitle">
            Ask questions about a single document and review verified passage citations.
          </p>
        </div>
        <button type="button" className="btn btn--secondary" onClick={onGoToDocuments}>
          Browse My Documents
        </button>
      </header>

      {readyDocuments.length === 0 ? (
        <section className="panel empty-box">
          <h2 className="panel__title">No ready documents available yet</h2>
          <p className="empty-state">
            Upload a PDF, DOCX, TXT, or Markdown file first so the AI Assistant has document
            content to reference.
          </p>
          <button type="button" className="btn" onClick={onGoToDocuments}>
            Go to My Documents
          </button>
        </section>
      ) : (
        <QAPanel
          selectedDocument={effectiveDoc}
          aiConfigured={aiConfigured}
          availableReadyDocs={readyDocuments}
          title="Document Q&A Chat"
          onSelectDocumentId={onSelectDocumentId}
          onOpenSettings={onOpenSettings}
        />
      )}
    </div>
  );
}
