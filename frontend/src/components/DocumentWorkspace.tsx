import { useState } from "react";

import type { DocumentItem } from "../types/api";
import { QAPanel } from "./QAPanel";
import { SearchPanel } from "./SearchPanel";
import { SummaryPanel } from "./SummaryPanel";

export type WorkspaceTab = "summary" | "qa" | "search";

interface DocumentWorkspaceProps {
  document: DocumentItem;
  aiConfigured: boolean;
  lastDeletedId: string | null;
  onBackToDocuments: () => void;
  onOpenSettings: () => void;
  onSummaryGenerated: (documentId: string) => void;
}

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function DocumentWorkspace({
  document,
  aiConfigured,
  lastDeletedId,
  onBackToDocuments,
  onOpenSettings,
  onSummaryGenerated,
}: DocumentWorkspaceProps) {
  const [activeTab, setActiveTab] = useState<WorkspaceTab>("summary");

  return (
    <>
      <div className="page-header">
        <div>
          <button
            type="button"
            className="btn btn--secondary"
            style={{ marginBottom: "0.65rem" }}
            onClick={onBackToDocuments}
          >
            &larr; Back to My Documents
          </button>
          <h1 className="page-header__title">{document.display_name}</h1>
          <p className="page-header__desc">
            Document Workspace — inspect details, generate a summary, ask questions, or search
            inside this file.
          </p>
        </div>
        <span className={`badge badge--${document.status}`}>{document.status}</span>
      </div>

      <section className="panel" aria-labelledby="doc-info-heading">
        <h2 id="doc-info-heading" className="panel__title">
          Document Information
        </h2>
        <div className="workspace-meta-grid">
          <div>
            <span className="meta-stat__label">Format</span>
            <span className="meta-stat__value">{document.file_type.toUpperCase()}</span>
          </div>
          <div>
            <span className="meta-stat__label">Size</span>
            <span className="meta-stat__value">{formatBytes(document.file_size_bytes)}</span>
          </div>
          <div>
            <span className="meta-stat__label">Uploaded</span>
            <span className="meta-stat__value">
              {new Date(document.uploaded_at).toLocaleString()}
            </span>
          </div>
          <div>
            <span className="meta-stat__label">Extracted Text</span>
            <span className="meta-stat__value">
              {document.char_count.toLocaleString()} chars
              {document.page_count !== null ? ` (${document.page_count} pages)` : ""}
            </span>
          </div>
        </div>

        {document.status_message ? (
          <div className="notice-banner notice-banner--warn" role="status">
            <span>{document.status_message}</span>
          </div>
        ) : null}

        <div className="action-tabs" role="tablist" aria-label="Document workspace actions">
          <button
            type="button"
            role="tab"
            aria-selected={activeTab === "summary"}
            className={`action-tab ${activeTab === "summary" ? "action-tab--active" : ""}`}
            onClick={() => setActiveTab("summary")}
          >
            <span>1. Generate Summary</span>
            <span className="action-tab__hint">Get key takeaways grounded in this file</span>
          </button>

          <button
            type="button"
            role="tab"
            aria-selected={activeTab === "qa"}
            className={`action-tab ${activeTab === "qa" ? "action-tab--active" : ""}`}
            onClick={() => setActiveTab("qa")}
          >
            <span>2. Ask Questions</span>
            <span className="action-tab__hint">Chat with verified passage citations</span>
          </button>

          <button
            type="button"
            role="tab"
            aria-selected={activeTab === "search"}
            className={`action-tab ${activeTab === "search" ? "action-tab--active" : ""}`}
            onClick={() => setActiveTab("search")}
          >
            <span>3. Search Within Document</span>
            <span className="action-tab__hint">Find exact keywords &amp; snippets</span>
          </button>
        </div>
      </section>

      {activeTab === "summary" ? (
        <SummaryPanel
          selectedDocument={document}
          aiConfigured={aiConfigured}
          onOpenSettings={onOpenSettings}
          onSummaryGenerated={onSummaryGenerated}
        />
      ) : activeTab === "qa" ? (
        <QAPanel
          selectedDocument={document}
          aiConfigured={aiConfigured}
          onOpenSettings={onOpenSettings}
        />
      ) : (
        <SearchPanel
          hasDocuments={true}
          selectedDocumentId={document.id}
          scopedDocumentId={document.id}
          scopedDocumentName={document.display_name}
          lastDeletedId={lastDeletedId}
          onSelectDocument={() => setActiveTab("qa")}
        />
      )}
    </>
  );
}
