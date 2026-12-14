import { useEffect, useRef, useState } from "react";

import {
  ApiError,
  generateDocumentSummary,
  getDocumentDetail,
} from "../services/apiClient";
import type { DocumentItem, SummaryMeta } from "../types/api";
import { ErrorBanner } from "./ErrorBanner";

interface SummaryPanelProps {
  selectedDocument: DocumentItem | null;
  aiConfigured?: boolean;
  onOpenSettings?: () => void;
  onSummaryGenerated?: (documentId: string) => void;
}

export function SummaryPanel({
  selectedDocument,
  aiConfigured = true,
  onOpenSettings,
  onSummaryGenerated,
}: SummaryPanelProps) {
  const [summary, setSummary] = useState<SummaryMeta | null>(null);
  const [isCached, setIsCached] = useState(false);
  const [isLoadingCached, setIsLoadingCached] = useState(false);
  const [isGenerating, setIsGenerating] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [lastRefreshFlag, setLastRefreshFlag] = useState(false);
  const loadedDocIdRef = useRef<string | null>(null);

  const selectedId = selectedDocument?.id ?? null;
  const hasSummary = selectedDocument?.has_summary ?? false;
  const isReady = selectedDocument?.status === "ready";
  const isBusy = isLoadingCached || isGenerating;

  useEffect(() => {
    setSummary(null);
    setIsCached(false);
    setErrorMessage(null);
    setIsLoadingCached(false);
    loadedDocIdRef.current = null;
  }, [selectedId]);

  useEffect(() => {
    if (!selectedId || !isReady || !hasSummary || loadedDocIdRef.current === selectedId) {
      return;
    }

    let cancelled = false;
    setIsLoadingCached(true);
    void getDocumentDetail(selectedId)
      .then((detail) => {
        if (cancelled) return;
        loadedDocIdRef.current = selectedId;
        if (detail.summary) {
          setSummary(detail.summary);
          setIsCached(true);
        }
      })
      .catch((err) => {
        if (cancelled) return;
        setErrorMessage(
          err instanceof ApiError ? err.message : "Unable to load saved summary.",
        );
      })
      .finally(() => {
        if (!cancelled) {
          setIsLoadingCached(false);
        }
      });

    return () => {
      cancelled = true;
    };
  }, [selectedId, isReady, hasSummary]);

  async function handleGenerate(forceRefresh: boolean) {
    if (!selectedDocument || !isReady || isBusy) return;
    setErrorMessage(null);
    setLastRefreshFlag(forceRefresh);
    setIsGenerating(true);

    try {
      const result = await generateDocumentSummary(selectedDocument.id, forceRefresh);
      loadedDocIdRef.current = selectedDocument.id;
      setSummary({
        summary_text: result.summary_text,
        model_name: result.model_name,
        generated_at: result.generated_at,
      });
      setIsCached(result.cached);
      onSummaryGenerated?.(selectedDocument.id);
    } catch (err) {
      setErrorMessage(
        err instanceof ApiError
          ? err.message
          : "Unable to generate document summary right now.",
      );
    } finally {
      setIsGenerating(false);
    }
  }

  return (
    <section className="panel" aria-labelledby="summary-heading">
      <div className="panel__header summary-header">
        <h2 id="summary-heading" className="panel__title">
          Document Summary
        </h2>
        <button
          type="button"
          className="btn"
          disabled={!isReady || isBusy || !aiConfigured}
          onClick={() => void handleGenerate(summary !== null)}
        >
          {isGenerating
            ? "Summarizing..."
            : summary
              ? "Refresh Summary"
              : "Generate Summary"}
        </button>
      </div>

      {!aiConfigured ? (
        <div className="notice-banner notice-banner--warn" role="status">
          <div className="notice-banner__body">
            <strong>AI provider not configured.</strong> Summary generation is unavailable until
            you configure an API key in local environment settings. Document uploads and keyword
            search still work normally.
          </div>
          {onOpenSettings ? (
            <button type="button" className="btn btn--secondary btn--small" onClick={onOpenSettings}>
              Configure in Settings
            </button>
          ) : null}
        </div>
      ) : null}

      {!selectedDocument ? (
        <p className="empty-state" role="status">
          Select a ready document from the library to view or generate a summary.
        </p>
      ) : !isReady ? (
        <p className="empty-state" role="status">
          &ldquo;{selectedDocument.display_name}&rdquo; is {selectedDocument.status} and cannot be
          summarized. Select a ready document.
        </p>
      ) : (
        <p className="qa-target">
          Selected document: <strong>{selectedDocument.display_name}</strong>
        </p>
      )}

      {errorMessage ? (
        <ErrorBanner
          message={errorMessage}
          onRetry={isReady && !isBusy ? () => void handleGenerate(lastRefreshFlag) : undefined}
          onDismiss={() => setErrorMessage(null)}
        />
      ) : null}

      {isLoadingCached ? (
        <p className="status-note" role="status">
          Loading saved summary...
        </p>
      ) : isGenerating ? (
        <p className="status-note" role="status">
          Generating document summary...
        </p>
      ) : summary ? (
        <div className="qa-answer-box">
          <div className="summary-meta">
            <span>{isCached ? "Cached summary" : "Newly generated"}</span>
            <span>{new Date(summary.generated_at).toLocaleString()}</span>
            {summary.model_name ? <span>{summary.model_name}</span> : null}
          </div>
          <p className="qa-answer">{summary.summary_text}</p>
        </div>
      ) : isReady ? (
        <p className="empty-state">
          No summary generated yet. Click &ldquo;Generate Summary&rdquo; to create one.
        </p>
      ) : null}
    </section>
  );
}
