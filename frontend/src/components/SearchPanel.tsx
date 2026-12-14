import { useState } from "react";
import type { FormEvent, ReactNode } from "react";

import { ApiError, searchDocuments } from "../services/apiClient";
import type { MatchOffset, SearchResponse, SearchSnippet } from "../types/api";
import { ErrorBanner } from "./ErrorBanner";

interface SearchPanelProps {
  hasDocuments: boolean;
  selectedDocumentId: string | null;
  lastDeletedId?: string | null;
  scopedDocumentId?: string | null;
  scopedDocumentName?: string;
  onSelectDocument: (documentId: string) => void;
}

function renderHighlightedSnippet(snippet: string, offsets: MatchOffset[]): ReactNode[] {
  if (!offsets.length) {
    return [snippet];
  }
  const sorted = [...offsets].sort((a, b) => a.start - b.start);
  const nodes: ReactNode[] = [];
  let cursor = 0;

  for (const offset of sorted) {
    const start = Math.max(cursor, Math.min(offset.start, snippet.length));
    const end = Math.max(start, Math.min(offset.end, snippet.length));
    if (start > cursor) {
      nodes.push(snippet.slice(cursor, start));
    }
    if (end > start) {
      nodes.push(
        <mark key={`${start}-${end}`} className="search-highlight">
          {snippet.slice(start, end)}
        </mark>,
      );
    }
    cursor = end;
  }

  if (cursor < snippet.length) {
    nodes.push(snippet.slice(cursor));
  }
  return nodes;
}

function formatSnippetLocator(snippet: SearchSnippet): string {
  const parts: string[] = [];
  if (snippet.page_number !== null) {
    parts.push(`Page ${snippet.page_number}`);
  }
  if (snippet.section_label) {
    parts.push(snippet.section_label);
  }
  parts.push(`Passage ${snippet.chunk_index + 1}`);
  return parts.join(" • ");
}

export function SearchPanel({
  hasDocuments,
  selectedDocumentId,
  lastDeletedId,
  scopedDocumentId = null,
  scopedDocumentName,
  onSelectDocument,
}: SearchPanelProps) {
  const [query, setQuery] = useState("");
  const [isSearching, setIsSearching] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [validationNote, setValidationNote] = useState<string | null>(null);
  const [response, setResponse] = useState<SearchResponse | null>(null);
  const [lastSubmittedQuery, setLastSubmittedQuery] = useState<string | null>(null);

  async function runSearch(term: string) {
    const trimmed = term.trim();
    setErrorMessage(null);
    setValidationNote(null);

    if (!trimmed) {
      setValidationNote("Enter one or more keywords to search.");
      return;
    }

    setLastSubmittedQuery(trimmed);
    setIsSearching(true);
    try {
      const data = scopedDocumentId
        ? await searchDocuments(trimmed, 50)
        : await searchDocuments(trimmed);
      setResponse(data);
    } catch (err) {
      const message =
        err instanceof ApiError ? err.message : "Unable to search documents right now.";
      setErrorMessage(message);
    } finally {
      setIsSearching(false);
    }
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void runSearch(query);
  }

  function handleClear() {
    setQuery("");
    setResponse(null);
    setErrorMessage(null);
    setValidationNote(null);
    setLastSubmittedQuery(null);
  }

  const visibleResults = response
    ? response.results.filter(
        (item) =>
          item.document_id !== lastDeletedId &&
          (!scopedDocumentId || item.document_id === scopedDocumentId)
      )
    : [];

  return (
    <section className="panel" aria-labelledby="search-heading">
      <div className="panel__header">
        <div>
          <h2 id="search-heading" className="panel__title">
            {scopedDocumentId ? "Search Within Document" : "Keyword Search"}
          </h2>
          {scopedDocumentName ? (
            <p className="panel__subtitle">
              Searching excerpts inside <strong>{scopedDocumentName}</strong>.
            </p>
          ) : null}
        </div>
      </div>

      {!hasDocuments ? (
        <p className="empty-state">
          Upload a document first to search across extracted document text.
        </p>
      ) : null}

      <form className="search-form" onSubmit={handleSubmit}>
        <label htmlFor="keyword-search-input" className="sr-only">
          Search documents
        </label>
        <input
          id="keyword-search-input"
          type="search"
          className="search-form__input"
          value={query}
          placeholder="Search keywords across uploaded documents..."
          disabled={isSearching}
          onChange={(event) => {
            setQuery(event.target.value);
            if (validationNote) setValidationNote(null);
          }}
        />
        <button type="submit" className="btn" disabled={isSearching}>
          {isSearching ? "Searching..." : "Search"}
        </button>
        {query || response ? (
          <button
            type="button"
            className="btn btn--secondary"
            disabled={isSearching}
            onClick={handleClear}
          >
            Clear
          </button>
        ) : null}
      </form>

      {validationNote ? (
        <p className="status-note" role="status">
          {validationNote}
        </p>
      ) : null}

      {errorMessage ? (
        <ErrorBanner
          message={errorMessage}
          onRetry={
            lastSubmittedQuery && !isSearching
              ? () => void runSearch(lastSubmittedQuery)
              : undefined
          }
          onDismiss={() => setErrorMessage(null)}
        />
      ) : null}

      {isSearching ? (
        <p className="status-note" role="status">
          Searching documents...
        </p>
      ) : response ? (
        visibleResults.length === 0 ? (
          <p className="empty-state">
            {scopedDocumentName
              ? `No matching excerpts found in "${scopedDocumentName}" for "${response.query}".`
              : `No matching documents found for "${response.query}". Check spelling or try broader keywords.`}
          </p>
        ) : (
          <ul className="search-results">
            {visibleResults.map((item) => {
              const isSelected = item.document_id === selectedDocumentId;
              return (
                <li
                  key={item.document_id}
                  className={`search-card ${isSelected ? "doc-card--selected" : ""}`}
                >
                  <button
                    type="button"
                    className="doc-card__select"
                    onClick={() => onSelectDocument(item.document_id)}
                  >
                    <div className="doc-card__top">
                      <span className="doc-card__name">{item.display_name}</span>
                      <span className="badge badge--ready">
                        {item.match_count} {item.match_count === 1 ? "match" : "matches"}
                      </span>
                    </div>
                    <div className="doc-card__meta">
                      <span>{item.file_type.toUpperCase()}</span>
                      <span>{new Date(item.uploaded_at).toLocaleString()}</span>
                    </div>
                  </button>
                  <ul className="snippet-list">
                    {item.snippets.map((snip) => (
                      <li key={snip.chunk_uid} className="snippet-item">
                        <div className="snippet-item__locator">{formatSnippetLocator(snip)}</div>
                        <p className="snippet-item__text">
                          {renderHighlightedSnippet(snip.snippet, snip.match_offsets)}
                        </p>
                      </li>
                    ))}
                  </ul>
                </li>
              );
            })}
          </ul>
        )
      ) : null}
    </section>
  );
}
