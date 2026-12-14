-- DocuMind Baseline MVP SQLite Schema
-- Enforces foreign keys, 10 MB upload cap, allowlisted file types, and FTS5 sync.

CREATE TABLE IF NOT EXISTS documents (
    id TEXT PRIMARY KEY,
    display_name TEXT NOT NULL,
    stored_filename TEXT NOT NULL UNIQUE,
    file_type TEXT NOT NULL CHECK (file_type IN ('pdf', 'docx', 'txt', 'md')),
    file_size_bytes INTEGER NOT NULL CHECK (file_size_bytes > 0 AND file_size_bytes <= 10485760),
    status TEXT NOT NULL CHECK (status IN ('processing', 'ready', 'empty', 'error')),
    status_message TEXT,
    page_count INTEGER,
    char_count INTEGER NOT NULL DEFAULT 0,
    uploaded_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_documents_uploaded_at
    ON documents(uploaded_at DESC);

CREATE INDEX IF NOT EXISTS idx_documents_file_type
    ON documents(file_type);

CREATE INDEX IF NOT EXISTS idx_documents_display_name
    ON documents(display_name COLLATE NOCASE);

CREATE TABLE IF NOT EXISTS document_chunks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    chunk_uid TEXT NOT NULL UNIQUE,
    document_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    chunk_index INTEGER NOT NULL CHECK (chunk_index >= 0),
    page_number INTEGER,
    section_label TEXT,
    content TEXT NOT NULL,
    UNIQUE (document_id, chunk_index)
);

CREATE INDEX IF NOT EXISTS idx_chunks_document_id_order
    ON document_chunks(document_id, chunk_index);

CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(
    content,
    document_id UNINDEXED,
    content='document_chunks',
    content_rowid='id',
    tokenize='unicode61'
);

CREATE TRIGGER IF NOT EXISTS trg_document_chunks_ai
AFTER INSERT ON document_chunks BEGIN
    INSERT INTO chunks_fts(rowid, content, document_id)
    VALUES (new.id, new.content, new.document_id);
END;

CREATE TRIGGER IF NOT EXISTS trg_document_chunks_ad
AFTER DELETE ON document_chunks BEGIN
    INSERT INTO chunks_fts(chunks_fts, rowid, content, document_id)
    VALUES ('delete', old.id, old.content, old.document_id);
END;

CREATE TRIGGER IF NOT EXISTS trg_document_chunks_au
AFTER UPDATE ON document_chunks BEGIN
    INSERT INTO chunks_fts(chunks_fts, rowid, content, document_id)
    VALUES ('delete', old.id, old.content, old.document_id);
    INSERT INTO chunks_fts(rowid, content, document_id)
    VALUES (new.id, new.content, new.document_id);
END;

CREATE TABLE IF NOT EXISTS document_summaries (
    document_id TEXT PRIMARY KEY REFERENCES documents(id) ON DELETE CASCADE,
    summary_text TEXT NOT NULL,
    model_name TEXT,
    generated_at TEXT NOT NULL
);
