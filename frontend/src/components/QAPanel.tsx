import { useEffect, useState } from "react";
import type { FormEvent } from "react";

import { ApiError, askDocumentQuestion } from "../services/apiClient";
import type { DocumentItem, QAResponse, SourceReference } from "../types/api";
import { ErrorBanner } from "./ErrorBanner";

interface QAPanelProps {
  selectedDocument: DocumentItem | null;
  aiConfigured?: boolean;
  availableReadyDocs?: DocumentItem[];
  title?: string;
  onSelectDocumentId?: (documentId: string) => void;
  onOpenSettings?: () => void;
}

interface ChatTurn {
  id: string;
  question: string;
  response: QAResponse;
}

function formatCitationLocator(citation: SourceReference): string {
  const parts: string[] = [citation.document_name];
  if (citation.page_number !== null) {
    parts.push(`Page ${citation.page_number}`);
  }
  if (citation.section_label) {
    parts.push(citation.section_label);
  }
  parts.push(`Passage ${citation.chunk_index + 1}`);
  return parts.join(" • ");
}

export function QAPanel({
  selectedDocument,
  aiConfigured = true,
  availableReadyDocs,
  title = "Ask Questions",
  onSelectDocumentId,
  onOpenSettings,
}: QAPanelProps) {
  const [question, setQuestion] = useState("");
  const [isAsking, setIsAsking] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [validationNote, setValidationNote] = useState<string | null>(null);
  const [turns, setTurns] = useState<ChatTurn[]>([]);
  const [lastAskedQuestion, setLastAskedQuestion] = useState<string | null>(null);

  const selectedId = selectedDocument?.id ?? null;
  const isReady = selectedDocument?.status === "ready";

  useEffect(() => {
    setTurns([]);
    setErrorMessage(null);
    setValidationNote(null);
    setLastAskedQuestion(null);
  }, [selectedId]);

  async function submitQuestion(text: string) {
    if (!selectedDocument || !isReady || !aiConfigured) return;
    const trimmed = text.trim();
    setErrorMessage(null);
    setValidationNote(null);

    if (!trimmed) {
      setValidationNote("Enter a question about the selected document.");
      return;
    }

    setLastAskedQuestion(trimmed);
    setIsAsking(true);
    try {
      const result = await askDocumentQuestion(selectedDocument.id, trimmed);
      setTurns((prev) => [
        ...prev,
        { id: `${Date.now()}-${prev.length}`, question: trimmed, response: result },
      ]);
      setQuestion("");
    } catch (err) {
      const msg =
        err instanceof ApiError
          ? err.message
          : "Unable to answer your question right now. Please try again.";
      setErrorMessage(msg);
    } finally {
      setIsAsking(false);
    }
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void submitQuestion(question);
  }

  return (
    <section className="panel" aria-labelledby="qa-heading">
      <div className="panel__header">
        <div>
          <h2 id="qa-heading" className="panel__title">
            {title}
          </h2>
          <p className="panel__subtitle">
            Answers are grounded strictly in the selected document and include verifiable source
            citations.
          </p>
        </div>

        {availableReadyDocs && onSelectDocumentId ? (
          <div className="field-inline">
            <label htmlFor="assistant-doc-select" className="field-inline__label">
              Active document
            </label>
            <select
              id="assistant-doc-select"
              className="select-input"
              value={selectedId ?? ""}
              onChange={(event) => onSelectDocumentId(event.target.value)}
            >
              <option value="" disabled>
                Choose a document...
              </option>
              {availableReadyDocs.map((doc) => (
                <option key={doc.id} value={doc.id}>
                  {doc.display_name}
                </option>
              ))}
            </select>
          </div>
        ) : null}
      </div>

      {!aiConfigured ? (
        <div className="notice-banner notice-banner--warn" role="status">
          <div className="notice-banner__body">
            <strong>AI Assistant is paused.</strong> No AI API key is configured, so question
            answering is currently disabled. Uploading documents and keyword search continue to work.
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
          Select a ready document from the library to ask natural-language questions.
        </p>
      ) : !isReady ? (
        <p className="empty-state" role="status">
          &ldquo;{selectedDocument.display_name}&rdquo; is {selectedDocument.status} and cannot be
          queried. Select a ready document.
        </p>
      ) : (
        <p className="qa-target">
          Asking about: <strong>{selectedDocument.display_name}</strong>
        </p>
      )}

      {turns.length > 0 ? (
        <div className="chat-thread" aria-live="polite">
          {turns.map((turn) => (
            <div key={turn.id} className="chat-turn">
              <div className="chat-bubble chat-bubble--user">
                <div className="chat-bubble__label">You</div>
                <p>{turn.question}</p>
              </div>
              {!turn.response.sufficient_information ? (
                <div
                  className="chat-bubble chat-bubble--assistant chat-bubble--insufficient qa-insufficient"
                  role="status"
                >
                  <div className="chat-bubble__label">DocuMind AI • Insufficient context</div>
                  <p className="qa-answer">{turn.response.answer}</p>
                  <p className="chat-helper-note">
                    Tip: Try rephrasing your question or check if the topic appears via Keyword
                    Search.
                  </p>
                </div>
              ) : (
                <div className="chat-bubble chat-bubble--assistant">
                  <div className="chat-bubble__label">DocuMind AI</div>
                  <p className="qa-answer">{turn.response.answer}</p>
                  <div className="qa-citations">
                    <h3 className="qa-citations__title">
                      Source References ({turn.response.citations.length})
                    </h3>
                    <ul className="snippet-list">
                      {turn.response.citations.map((citation) => (
                        <li key={citation.chunk_uid} className="snippet-item">
                          <div className="snippet-item__locator">
                            {formatCitationLocator(citation)}
                          </div>
                          <p className="snippet-item__text">{citation.excerpt}</p>
                        </li>
                      ))}
                    </ul>
                  </div>
                </div>
              )}
            </div>
          ))}
        </div>
      ) : null}

      <form className="search-form" onSubmit={handleSubmit}>
        <label htmlFor="qa-question-input" className="sr-only">
          Ask a question
        </label>
        <input
          id="qa-question-input"
          type="text"
          className="search-form__input"
          value={question}
          placeholder={
            !aiConfigured
              ? "Configure an AI API key in Settings to ask questions..."
              : isReady
                ? "Ask a question grounded in the selected document..."
                : "Select a ready document first..."
          }
          disabled={!isReady || isAsking || !aiConfigured}
          onChange={(event) => {
            setQuestion(event.target.value);
            if (validationNote) setValidationNote(null);
          }}
        />
        <button type="submit" className="btn" disabled={!isReady || isAsking || !aiConfigured}>
          {isAsking ? "Answering..." : "Ask"}
        </button>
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
            lastAskedQuestion && isReady && !isAsking && aiConfigured
              ? () => void submitQuestion(lastAskedQuestion)
              : undefined
          }
          onDismiss={() => setErrorMessage(null)}
        />
      ) : null}

      {isAsking ? (
        <p className="status-note" role="status">
          Generating grounded answer...
        </p>
      ) : null}
    </section>
  );
}
