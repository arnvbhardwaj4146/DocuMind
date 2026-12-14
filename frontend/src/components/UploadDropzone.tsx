import { useRef, useState } from "react";
import type { ChangeEvent, DragEvent } from "react";

import { ApiError, uploadDocument } from "../services/apiClient";
import type { DocumentItem } from "../types/api";
import { ErrorBanner } from "./ErrorBanner";

const MAX_BYTES = 10_485_760;
const ALLOWED_EXTS = [".pdf", ".docx", ".txt", ".md"];

interface UploadDropzoneProps {
  onUploaded: (doc: DocumentItem) => void;
  onOpenDocument?: (doc: DocumentItem) => void;
}

function hasAllowedExtension(fileName: string): boolean {
  const lower = fileName.toLowerCase();
  return ALLOWED_EXTS.some((ext) => lower.endsWith(ext));
}

export function UploadDropzone({ onUploaded, onOpenDocument }: UploadDropzoneProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [uploadedDoc, setUploadedDoc] = useState<DocumentItem | null>(null);
  const [lastFile, setLastFile] = useState<File | null>(null);

  async function processFile(file: File) {
    setErrorMessage(null);
    setUploadedDoc(null);
    setLastFile(file);

    if (!hasAllowedExtension(file.name)) {
      setErrorMessage("Unsupported file type. Allowed formats: .pdf, .docx, .txt, and .md.");
      return;
    }
    if (file.size === 0) {
      setErrorMessage("Uploaded file is empty (0 bytes).");
      return;
    }
    if (file.size > MAX_BYTES) {
      setErrorMessage("Uploaded file exceeds the maximum allowed size of 10 MB.");
      return;
    }

    setIsUploading(true);
    try {
      const created = await uploadDocument(file);
      setLastFile(null);
      setUploadedDoc(created);
      onUploaded(created);
    } catch (err) {
      const msg =
        err instanceof ApiError
          ? err.message
          : "Unable to upload document. Please try again.";
      setErrorMessage(msg);
    } finally {
      setIsUploading(false);
      if (inputRef.current) {
        inputRef.current.value = "";
      }
    }
  }

  function handleFileChange(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    if (file) {
      void processFile(file);
    }
  }

  function handleDragOver(event: DragEvent<HTMLDivElement>) {
    event.preventDefault();
    if (!isUploading) {
      setIsDragging(true);
    }
  }

  function handleDragLeave() {
    setIsDragging(false);
  }

  function handleDrop(event: DragEvent<HTMLDivElement>) {
    event.preventDefault();
    setIsDragging(false);
    if (isUploading) return;
    const file = event.dataTransfer.files?.[0];
    if (file) {
      void processFile(file);
    }
  }

  return (
    <section className="panel" aria-labelledby="upload-heading">
      <div className="panel__header">
        <div>
          <h2 id="upload-heading" className="panel__title">
            Upload Document
          </h2>
          <p className="panel__subtitle">
            Add a file to extract its text and make it searchable.
          </p>
        </div>
        <button
          type="button"
          className="btn"
          disabled={isUploading}
          onClick={() => inputRef.current?.click()}
        >
          {isUploading ? "Processing..." : "Upload Document"}
        </button>
      </div>

      <div
        className={`dropzone ${isDragging ? "dropzone--active" : ""}`}
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
        onDrop={handleDrop}
      >
        <input
          ref={inputRef}
          id="document-upload-input"
          type="file"
          accept=".pdf,.docx,.txt,.md"
          className="sr-only"
          disabled={isUploading}
          onChange={handleFileChange}
        />
        <div className="dropzone__icon" aria-hidden="true">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
            <polyline points="17 8 12 3 7 8" />
            <line x1="12" y1="3" x2="12" y2="15" />
          </svg>
        </div>
        <p className="dropzone__prompt">
          {isUploading
            ? "Uploading and extracting text..."
            : "Drag and drop a file here, or choose a file from your computer."}
        </p>
        <p className="dropzone__hint">Supported formats: .pdf, .docx, .txt, .md (max 10 MB)</p>
      </div>

      {uploadedDoc ? (
        <div className="notice-banner notice-banner--success" role="status">
          <span>
            Uploaded <strong>{uploadedDoc.display_name}</strong> ({uploadedDoc.status}).
          </span>
          {onOpenDocument ? (
            <button
              type="button"
              className="btn btn--secondary"
              onClick={() => onOpenDocument(uploadedDoc)}
            >
              Open Workspace
            </button>
          ) : null}
        </div>
      ) : null}

      {errorMessage ? (
        <ErrorBanner
          message={errorMessage}
          onRetry={lastFile && !isUploading ? () => void processFile(lastFile) : undefined}
          onDismiss={() => setErrorMessage(null)}
        />
      ) : null}
    </section>
  );
}
