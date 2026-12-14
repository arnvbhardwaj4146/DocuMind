import type { DocumentItem } from "../types/api";
import type { NavSection } from "./Sidebar";
import { UploadDropzone } from "./UploadDropzone";

interface HomePageProps {
  recentDocuments: DocumentItem[];
  onUploaded: (doc: DocumentItem) => void;
  onOpenDocument: (doc: DocumentItem) => void;
  onNavigate: (section: NavSection) => void;
}

function formatDateShort(isoTimestamp: string): string {
  const parsed = new Date(isoTimestamp);
  return Number.isNaN(parsed.getTime()) ? isoTimestamp : parsed.toLocaleDateString();
}

export function HomePage({
  recentDocuments,
  onUploaded,
  onOpenDocument,
  onNavigate,
}: HomePageProps) {
  const recent = recentDocuments.slice(0, 5);
  const firstReadyDoc = recentDocuments.find((doc) => doc.status === "ready") ?? null;

  return (
    <>
      <section className="hero-card" aria-labelledby="welcome-heading">
        <h1 id="welcome-heading" className="hero-card__title">
          Welcome to DocuMind
        </h1>
        <p className="hero-card__text">
          Your private, local AI document workspace. Upload PDF, Word, text, or Markdown files to
          organize your library, search contents in seconds, generate summaries, and ask grounded
          questions with source citations.
        </p>
      </section>

      <UploadDropzone onUploaded={onUploaded} onOpenDocument={onOpenDocument} />

      <section aria-labelledby="quick-actions-heading">
        <h2 id="quick-actions-heading" className="panel__title" style={{ marginBottom: "0.75rem" }}>
          What you can do with DocuMind
        </h2>
        <div className="quick-actions-grid">
          <button
            type="button"
            className="action-card"
            onClick={() => onNavigate("documents")}
          >
            <h3 className="action-card__title">1. Browse &amp; Search Library</h3>
            <p className="action-card__desc">
              Filter your documents by name, format, or status and run instant keyword searches.
            </p>
          </button>

          <button
            type="button"
            className="action-card"
            onClick={() => {
              if (firstReadyDoc) {
                onOpenDocument(firstReadyDoc);
              } else {
                onNavigate("documents");
              }
            }}
          >
            <h3 className="action-card__title">2. Summarize Documents</h3>
            <p className="action-card__desc">
              Open any ready document to generate and save a concise summary grounded in its text.
            </p>
          </button>

          <button
            type="button"
            className="action-card"
            onClick={() => onNavigate("assistant")}
          >
            <h3 className="action-card__title">3. Ask AI Assistant</h3>
            <p className="action-card__desc">
              Select a document and ask natural-language questions backed by verified passage
              citations.
            </p>
          </button>
        </div>
      </section>

      <section className="panel" aria-labelledby="recent-docs-heading">
        <div className="panel__header">
          <div>
            <h2 id="recent-docs-heading" className="panel__title">
              Recently Uploaded Documents
            </h2>
            <p className="panel__subtitle">Pick up where you left off or open a file workspace.</p>
          </div>
          {recentDocuments.length > 0 ? (
            <button
              type="button"
              className="btn btn--secondary"
              onClick={() => onNavigate("documents")}
            >
              View All ({recentDocuments.length})
            </button>
          ) : null}
        </div>

        {recent.length === 0 ? (
          <div className="empty-box">
            <p className="empty-state">
              No documents uploaded yet. Use the upload box above to add your first PDF, DOCX, TXT,
              or MD file.
            </p>
          </div>
        ) : (
          <ul className="doc-list">
            {recent.map((doc) => (
              <li key={doc.id} className="doc-card">
                <button
                  type="button"
                  className="doc-card__select"
                  onClick={() => onOpenDocument(doc)}
                >
                  <div className="doc-card__top">
                    <span className="doc-card__name">{doc.display_name}</span>
                    <span className={`badge badge--${doc.status}`}>{doc.status}</span>
                  </div>
                  <div className="doc-card__meta">
                    <span className="badge badge--type">{doc.file_type.toUpperCase()}</span>
                    <span>Uploaded {formatDateShort(doc.uploaded_at)}</span>
                  </div>
                </button>
                <div className="doc-card__actions">
                  <button
                    type="button"
                    className="btn btn--secondary"
                    onClick={() => onOpenDocument(doc)}
                  >
                    Open
                  </button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>
    </>
  );
}
