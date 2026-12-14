import { useEffect, useState } from "react";
import type { FormEvent } from "react";

import { ApiError, askDocumentQuestion } from "../services/apiClient";
import type { DocumentItem, QAResponse, SourceReference } from "../types/api";
import { ErrorBanner } from "./ErrorBanner";

interface QAPanelProps {
  selectedDocument: DocumentItem | null;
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

export function QAPanel({ selectedDocument }: QAPanelProps) {
  const [question, setQuestion] = useState("");
  const [isAsking, setIsAsking] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [validationNote, setValidationNote] = useState<string | null>(null);
  const [qaResult, setQaResult] = useState<QAResponse | null>(null);
  const [lastAskedQuestion, setLastAskedQuestion] = useState<string | null>(null);

  const selectedId = selectedDocument?.id ?? null;
  const isReady = selectedDocument?.status === "ready";

  useEffect(() => {
    setQaResult(null);
    setErrorMessage(null);
    setValidationNote(null);
    setLastAskedQuestion(null);
  }, [selectedId]);

  async function submitQuestion(text: string) {
    if (!selectedDocument || !isReady) return;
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
      setQaResult(result);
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
      <h2 id="qa-heading" className="panel__title">
        Ask a Question (Single Document)
      </h2>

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
          Selected document: <strong>{selectedDocument.display_name}</strong>
        </p>
      )}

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
            isReady
              ? "Ask a question grounded in the selected document..."
              : "Select a ready document first..."
          }
          disabled={!isReady || isAsking}
          onChange={(event) => {
            setQuestion(event.target.value);
            if (validationNote) setValidationNote(null);
          }}
        />
        <button type="submit" className="btn" disabled={!isReady || isAsking}>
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
            lastAskedQuestion && isReady && !isAsking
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
      ) : qaResult ? (
        <div className="qa-result">
          {!qaResult.sufficient_information ? (
            <div className="qa-insufficient" role="status">
              <p className="qa-answer">{qaResult.answer}</p>
            </div>
          ) : (
            <>
              <div className="qa-answer-box">
                <p className="qa-answer">{qaResult.answer}</p>
              </div>
              <div className="qa-citations">
                <h3 className="qa-citations__title">
                  Source References ({qaResult.citations.length})
                </h3>
                <ul className="snippet-list">
                  {qaResult.citations.map((citation) => (
                    <li key={citation.chunk_uid} className="snippet-item">
                      <div className="snippet-item__locator">
                        {formatCitationLocator(citation)}
                      </div>
                      <p className="snippet-item__text">{citation.excerpt}</p>
                    </li>
                  ))}
                </ul>
              </div>
            </>
          )}
        </div>
      ) : null}
    </section>
  );
}
