import { useRef, useState } from "react";
import type { ChangeEvent, DragEvent } from "react";

import { ApiError, uploadDocument } from "../services/apiClient";
import type { DocumentItem } from "../types/api";
import { ErrorBanner } from "./ErrorBanner";

const MAX_BYTES = 10_485_760;
const ALLOWED_EXTS = [".pdf", ".docx", ".txt", ".md"];

interface UploadDropzoneProps {
  onUploaded: (doc: DocumentItem) => void;
}

function hasAllowedExtension(fileName: string): boolean {
  const lower = fileName.toLowerCase();
  return ALLOWED_EXTS.some((ext) => lower.endsWith(ext));
}

export function UploadDropzone({ onUploaded }: UploadDropzoneProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [lastFile, setLastFile] = useState<File | null>(null);

  async function processFile(file: File) {
    setErrorMessage(null);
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
      <h2 id="upload-heading" className="panel__title">
        Upload Document
      </h2>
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
        <p className="dropzone__prompt">
          {isUploading
            ? "Uploading and extracting text..."
            : "Drag and drop a file here, or choose a file from your device."}
        </p>
        <p className="dropzone__hint">Supported formats: .pdf, .docx, .txt, .md (max 10 MB)</p>
        <button
          type="button"
          className="btn"
          disabled={isUploading}
          onClick={() => inputRef.current?.click()}
        >
          {isUploading ? "Processing..." : "Choose File"}
        </button>
      </div>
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
