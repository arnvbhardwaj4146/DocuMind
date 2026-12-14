# REST API Contracts: DocuMind Baseline MVP

**Feature**: `001-documind-mvp` | **Date**: 2026-12-13 | **Base Path**: `/api`

## Conventions & Error Handling

- **Content-Type**: `application/json` for all endpoints except `POST /api/documents` (`multipart/form-data`).
- **Standard Error Envelope**: All `4xx` and `5xx` responses return consistent JSON without stack traces:
  ```json
  {
    "detail": "Human-readable explanation of what went wrong.",
    "error_code": "UNSUPPORTED_FILE_TYPE"
  }
  ```
- **Common Error Codes**:
  - `400 BAD REQUEST`: `EMPTY_FILE`, `CORRUPTED_FILE`, `DOCUMENT_NOT_READY`, `INVALID_QUERY`
  - `404 NOT FOUND`: `DOCUMENT_NOT_FOUND`
  - `413 PAYLOAD TOO LARGE`: `FILE_TOO_LARGE` (> 10 MB)
  - `415 UNSUPPORTED MEDIA TYPE`: `UNSUPPORTED_FILE_TYPE` (not `.pdf`, `.docx`, `.txt`, `.md` or invalid magic bytes)
  - `422 UNPROCESSABLE ENTITY`: Pydantic validation failure (e.g., invalid `sort_by`, missing `question`)
  - `502 BAD GATEWAY`: `AI_NOT_CONFIGURED` (missing `AI_API_KEY` configuration) or `AI_PROVIDER_ERROR` (upstream AI service failure or malformed response)
  - `504 GATEWAY TIMEOUT`: `AI_TIMEOUT` (> `AI_TIMEOUT_SECONDS`, default 30s)

---

## 1. Health Check

### `GET /api/health`

Verifies backend availability and database connectivity. Backend startup succeeds even when `AI_API_KEY` is empty; `ai_configured` reports `false` when credentials are absent so upload, library, and keyword search remain usable.

- **Response `200 OK`**:
  ```json
  {
    "status": "ok",
    "ai_configured": true
  }
  ```

---

## 2. Upload Document

### `POST /api/documents`

Uploads, validates, extracts text, chunks, and indexes a single document.

- **Request**: `multipart/form-data` with field `file` (`.pdf`, `.docx`, `.txt`, or `.md`, `1 byte <= size <= 10 MB`).
- **Response `201 Created`** (`DocumentItem` schema, matching `GET /api/documents` items):
  ```json
  {
    "id": "b3f1c7e4-9b1c-4c31-9f32-7c90d56a2c11",
    "display_name": "lecture-notes.pdf",
    "file_type": "pdf",
    "file_size_bytes": 245760,
    "status": "ready",
    "status_message": null,
    "page_count": 12,
    "char_count": 18420,
    "uploaded_at": "2026-12-13T16:35:00Z",
    "has_summary": false
  }
  ```
- **Edge Case Behavior (`201 Created` with `status: "empty"` vs Synchronous Rejection)**:
  - Invalid extension / magic bytes -> `415 UNSUPPORTED_FILE_TYPE` (no DB record, not saved to disk).
  - Exceeds 10 MB (`10,485,760` bytes) -> `413 FILE_TOO_LARGE` (no DB record, not saved to disk).
  - 0-byte upload -> `400 EMPTY_FILE` (no DB record, not saved to disk).
  - Corrupted, password-protected, or unreadable-encoding files -> rejected synchronously with `400 CORRUPTED_FILE`, **no database record created**, and any temporary/uploaded file removed from disk.
  - Valid-structure files yielding 0 extractable characters (blank PDF, image-only scanned PDF, empty DOCX/TXT/MD) -> persisted with `201 Created`, `status: "empty"`, and a clear `status_message` explaining no selectable text was found (`FR-005`, `SC-006`).
  - `status: "error"` is reserved solely for unexpected failures occurring after a document has been accepted.

---

## 3. List, Sort & Filter Documents

### `GET /api/documents`

Returns documents in the library with optional sorting and filtering.

- **Query Parameters**:
  - `sort_by`: `uploaded_at` (default) | `name` | `file_type`
  - `sort_order`: `desc` (default) | `asc`
  - `file_type`: optional filter (`pdf` | `docx` | `txt` | `md`)
  - `status`: optional filter (`ready` | `empty` | `error`)
  - `name_filter`: optional case-insensitive substring match on `display_name`
- **Response `200 OK`**:
  ```json
  {
    "items": [
      {
        "id": "b3f1c7e4-9b1c-4c31-9f32-7c90d56a2c11",
        "display_name": "lecture-notes.pdf",
        "file_type": "pdf",
        "file_size_bytes": 245760,
        "status": "ready",
        "status_message": null,
        "page_count": 12,
        "char_count": 18420,
        "uploaded_at": "2026-12-13T16:35:00Z",
        "has_summary": true
      }
    ],
    "total": 1
  }
  ```

---

## 4. Get Document Details

### `GET /api/documents/{document_id}`

Returns metadata for a single document plus its cached summary if one has been generated.

- **Response `200 OK`**:
  ```json
  {
    "id": "b3f1c7e4-9b1c-4c31-9f32-7c90d56a2c11",
    "display_name": "lecture-notes.pdf",
    "file_type": "pdf",
    "file_size_bytes": 245760,
    "status": "ready",
    "status_message": null,
    "page_count": 12,
    "char_count": 18420,
    "uploaded_at": "2026-12-13T16:35:00Z",
    "summary": {
      "summary_text": "This document covers...",
      "model_name": "configured-model",
      "generated_at": "2026-12-13T16:36:10Z"
    }
  }
  ```
- **Errors**: `404 DOCUMENT_NOT_FOUND`

---

## 5. Delete Document

### `DELETE /api/documents/{document_id}`

Deletes the document, its chunks/FTS entries, any cached summary, and the stored file on disk.

- **Response `200 OK`**:
  ```json
  {
    "deleted": true,
    "id": "b3f1c7e4-9b1c-4c31-9f32-7c90d56a2c11"
  }
  ```
- **Errors**: `404 DOCUMENT_NOT_FOUND`

---

## 6. Keyword Search Across Library

### `GET /api/search`

Searches extracted text across all `ready` documents using SQLite FTS5 keyword matching.

- **Query Parameters**:
  - `q`: required string (`1 <= len(q.strip()) <= 1000`)
  - `limit`: optional integer (`1 <= limit <= 50`, default `20`)
- **Response `200 OK`**:
  ```json
  {
    "query": "neural network",
    "results": [
      {
        "document_id": "b3f1c7e4-9b1c-4c31-9f32-7c90d56a2c11",
        "display_name": "lecture-notes.pdf",
        "file_type": "pdf",
        "uploaded_at": "2026-12-13T16:35:00Z",
        "match_count": 3,
        "snippets": [
          {
            "chunk_uid": "b3f1c7e4-9b1c-4c31-9f32-7c90d56a2c11:4",
            "chunk_index": 4,
            "page_number": 3,
            "section_label": null,
            "snippet": "...a neural network learns weights through backpropagation...",
            "match_offsets": [
              { "start": 5, "end": 19 }
            ],
            "matched_terms": ["neural network"]
          }
        ]
      }
    ],
    "total_documents": 1
  }
  ```
- **Safe Highlighting Note**: `snippet` is always plain text (no raw HTML `<b>`/`<mark>` tags). `match_offsets` provides non-overlapping character `[start, end)` ranges within `snippet` (alongside `matched_terms`) so the React frontend slices `snippet` into ordinary text nodes and `<mark>` elements without `dangerouslySetInnerHTML`.
- **Errors**: `400 INVALID_QUERY` (blank query) or `422` (missing/overlong `q`).

---

## 7. Generate (or Retrieve) Document Summary

### `POST /api/documents/{document_id}/summary`

Generates a document-grounded AI summary for a `ready` document or returns the cached summary.

- **Request Body** (optional JSON, defaults shown):
  ```json
  {
    "force_refresh": false
  }
  ```
- **Response `200 OK`**:
  ```json
  {
    "document_id": "b3f1c7e4-9b1c-4c31-9f32-7c90d56a2c11",
    "display_name": "lecture-notes.pdf",
    "summary_text": "Key takeaways:\n- ...",
    "model_name": "configured-model",
    "generated_at": "2026-12-13T16:36:10Z",
    "cached": false
  }
  ```
- **Errors**:
  - `404 DOCUMENT_NOT_FOUND`
  - `400 DOCUMENT_NOT_READY` (if document `status != 'ready'`)
  - `502 AI_NOT_CONFIGURED` (when `AI_API_KEY` is missing/empty)
  - `502 AI_PROVIDER_ERROR`
  - `504 AI_TIMEOUT`

---

## 8. Single-Document Natural-Language Question Answering

### `POST /api/documents/{document_id}/qa`

Answers a natural-language question strictly using extracted passages from the single selected `document_id`.

- **Request Body**:
  ```json
  {
    "question": "What are the two main limitations mentioned in the conclusion?"
  }
  ```
  - Validation: `1 <= len(question.strip()) <= 1000`
- **Response `200 OK` (Sufficient Information)**:
  ```json
  {
    "document_id": "b3f1c7e4-9b1c-4c31-9f32-7c90d56a2c11",
    "document_name": "lecture-notes.pdf",
    "question": "What are the two main limitations mentioned in the conclusion?",
    "answer": "The document notes two limitations: small sample size and short evaluation duration.",
    "sufficient_information": true,
    "citations": [
      {
        "document_id": "b3f1c7e4-9b1c-4c31-9f32-7c90d56a2c11",
        "document_name": "lecture-notes.pdf",
        "chunk_uid": "b3f1c7e4-9b1c-4c31-9f32-7c90d56a2c11:11",
        "chunk_index": 11,
        "page_number": 9,
        "section_label": "Conclusion",
        "excerpt": "Two key limitations remain: the small sample size (n=24) and the four-week evaluation window..."
      }
    ]
  }
  ```
- **Response `200 OK` (Insufficient Information)**:
  ```json
  {
    "document_id": "b3f1c7e4-9b1c-4c31-9f32-7c90d56a2c11",
    "document_name": "lecture-notes.pdf",
    "question": "What was the project budget in 2024?",
    "answer": "The selected document does not contain sufficient information to answer this question.",
    "sufficient_information": false,
    "citations": []
  }
  ```
- **Errors**:
  - `404 DOCUMENT_NOT_FOUND`
  - `400 DOCUMENT_NOT_READY` (if document `status != 'ready'`)
  - `400 INVALID_QUERY` / `422` (blank or >1000-char question)
  - `502 AI_NOT_CONFIGURED` (when `AI_API_KEY` is missing/empty)
  - `502 AI_PROVIDER_ERROR`
  - `504 AI_TIMEOUT`
