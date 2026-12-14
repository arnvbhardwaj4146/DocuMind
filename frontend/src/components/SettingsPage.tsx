interface SettingsPageProps {
  aiConfigured: boolean | null;
  isCheckingHealth: boolean;
  healthError: string | null;
  onRefreshHealth: () => void;
  onBackHome: () => void;
}

export function SettingsPage({
  aiConfigured,
  isCheckingHealth,
  healthError,
  onRefreshHealth,
  onBackHome,
}: SettingsPageProps) {
  return (
    <div className="page-stack">
      <header className="page-header">
        <div>
          <h1 className="page-header__title">Settings &amp; AI Configuration</h1>
          <p className="page-header__subtitle">
            Manage local AI provider settings and check backend service status.
          </p>
        </div>
        <button type="button" className="btn btn--secondary" onClick={onBackHome}>
          Back to Home
        </button>
      </header>

      <section className="panel" aria-labelledby="ai-status-heading">
        <div className="panel__header">
          <div>
            <h2 id="ai-status-heading" className="panel__title">
              AI Provider Status
            </h2>
            <p className="panel__subtitle">
              DocuMind checks your local backend configuration via <code>/api/health</code>.
            </p>
          </div>
          <button
            type="button"
            className="btn btn--secondary"
            disabled={isCheckingHealth}
            onClick={onRefreshHealth}
          >
            {isCheckingHealth ? "Checking..." : "Recheck Status"}
          </button>
        </div>

        {healthError ? (
          <div className="notice-banner notice-banner--warn" role="alert">
            <div className="notice-banner__body">
              <strong>Backend status unavailable:</strong> {healthError}
            </div>
          </div>
        ) : aiConfigured ? (
          <div className="notice-banner notice-banner--success" role="status">
            <div className="notice-banner__body">
              <strong>AI provider is configured and ready.</strong> You can generate document
              summaries and ask grounded questions in the Document Workspace or AI Assistant.
            </div>
          </div>
        ) : (
          <div className="notice-banner notice-banner--warn" role="status">
            <div className="notice-banner__body">
              <strong>No AI API key detected in local configuration.</strong> Document uploads,
              organization, text extraction, and keyword search work normally without an AI key.
              Add an API key below to enable AI summaries and natural-language Q&amp;A.
            </div>
          </div>
        )}
      </section>

      <section className="panel" aria-labelledby="env-setup-heading">
        <div className="panel__header">
          <div>
            <h2 id="env-setup-heading" className="panel__title">
              How to Configure an AI Provider Locally
            </h2>
            <p className="panel__subtitle">
              DocuMind keeps API keys on your Windows PC only — never in the browser or Git.
            </p>
          </div>
        </div>

        <ol className="setup-steps">
          <li>
            Open or create the <code>.env</code> file in the root <code>DocuMind</code> folder.
          </li>
          <li>
            Add an OpenAI-compatible provider key, base URL, and model name:
            <pre className="code-block">
              {`AI_API_KEY=your-api-key-here\nAI_BASE_URL=https://api.openai.com/v1\nAI_MODEL=gpt-4o-mini`}
            </pre>
          </li>
          <li>
            Save the file, run <code>Stop-DocuMind.bat</code>, and launch{" "}
            <code>Start-DocuMind.bat</code> (or the desktop shortcut) so the backend reloads the
            updated environment variables.
          </li>
          <li>
            Return here and click <strong>Recheck Status</strong> to confirm AI features are active.
          </li>
        </ol>
      </section>

      <section className="panel" aria-labelledby="local-limits-heading">
        <h2 id="local-limits-heading" className="panel__title">
          Local Storage &amp; Document Limits
        </h2>
        <div className="workspace-meta-grid">
          <div className="meta-item">
            <span className="meta-item__label">Supported Formats</span>
            <span className="meta-item__value">PDF, DOCX, TXT, Markdown (.md)</span>
          </div>
          <div className="meta-item">
            <span className="meta-item__label">Maximum File Size</span>
            <span className="meta-item__value">10 MB per document</span>
          </div>
          <div className="meta-item">
            <span className="meta-item__label">Search Engine</span>
            <span className="meta-item__value">Local SQLite FTS5 Keyword Search</span>
          </div>
          <div className="meta-item">
            <span className="meta-item__label">Storage Location</span>
            <span className="meta-item__value">Local filesystem &amp; SQLite database</span>
          </div>
        </div>
      </section>
    </div>
  );
}
