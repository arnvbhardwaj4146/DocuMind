"""Parameterized SQLite repository operations for documents and passage chunks."""

import sqlite3
from typing import Any

from backend.schemas.document import (
    DocumentDetailResponse,
    DocumentFileType,
    DocumentItem,
    DocumentStatus,
    SortByField,
    SortOrder,
    SummaryMeta,
)
from backend.services.chunker import ChunkRecord

_SORT_COLUMNS: dict[SortByField, str] = {
    "uploaded_at": "d.uploaded_at",
    "name": "d.display_name COLLATE NOCASE",
    "file_type": "d.file_type",
}
_SORT_ORDERS: dict[SortOrder, str] = {"asc": "ASC", "desc": "DESC"}

_INSERT_DOC_SQL = """
    INSERT INTO documents (
        id, display_name, stored_filename, file_type, file_size_bytes,
        status, status_message, page_count, char_count, uploaded_at
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""
_INSERT_CHUNK_SQL = """
    INSERT INTO document_chunks (
        chunk_uid, document_id, chunk_index, page_number, section_label, content
    ) VALUES (?, ?, ?, ?, ?, ?)
"""


def _escape_like(value: str) -> str:
    """Escape SQLite LIKE wildcard characters."""
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _build_filter_clause(
    file_type: DocumentFileType | None,
    status: DocumentStatus | None,
    name_filter: str | None,
) -> tuple[str, list[Any]]:
    """Build parameterized WHERE clause and bind values for library filtering."""
    clauses: list[str] = []
    params: list[Any] = []
    if file_type is not None:
        clauses.append("d.file_type = ?")
        params.append(file_type)
    if status is not None:
        clauses.append("d.status = ?")
        params.append(status)
    if name_filter is not None and name_filter.strip():
        clauses.append("d.display_name LIKE ? ESCAPE '\\'")
        params.append(f"%{_escape_like(name_filter.strip())}%")
    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    return where_sql, params


def _row_to_document_item(row: sqlite3.Row) -> DocumentItem:
    """Map a SQLite row onto DocumentItem."""
    return DocumentItem(
        id=row["id"],
        display_name=row["display_name"],
        file_type=row["file_type"],
        file_size_bytes=row["file_size_bytes"],
        status=row["status"],
        status_message=row["status_message"],
        page_count=row["page_count"],
        char_count=row["char_count"],
        uploaded_at=row["uploaded_at"],
        has_summary=bool(row["has_summary"]),
    )


def create_document_with_chunks(
    conn: sqlite3.Connection,
    doc_record: dict[str, Any],
    chunks: list[ChunkRecord],
) -> None:
    """Insert a document row and all extracted chunks in one atomic transaction."""
    doc_params = (
        doc_record["id"],
        doc_record["display_name"],
        doc_record["stored_filename"],
        doc_record["file_type"],
        doc_record["file_size_bytes"],
        doc_record["status"],
        doc_record["status_message"],
        doc_record["page_count"],
        doc_record["char_count"],
        doc_record["uploaded_at"],
    )
    chunk_rows = [
        (c.chunk_uid, doc_record["id"], c.chunk_index, c.page_number, c.section_label, c.content)
        for c in chunks
    ]
    with conn:
        conn.execute(_INSERT_DOC_SQL, doc_params)
        if chunk_rows:
            conn.executemany(_INSERT_CHUNK_SQL, chunk_rows)


def list_documents(
    conn: sqlite3.Connection,
    *,
    sort_by: SortByField = "uploaded_at",
    sort_order: SortOrder = "desc",
    file_type: DocumentFileType | None = None,
    status: DocumentStatus | None = None,
    name_filter: str | None = None,
) -> list[DocumentItem]:
    """Query library documents with whitelisted sorting and optional filters."""
    where_sql, params = _build_filter_clause(file_type, status, name_filter)
    order_col = _SORT_COLUMNS[sort_by]
    order_dir = _SORT_ORDERS[sort_order]
    sql = f"""
        SELECT
            d.id, d.display_name, d.file_type, d.file_size_bytes,
            d.status, d.status_message, d.page_count, d.char_count, d.uploaded_at,
            CASE WHEN s.document_id IS NOT NULL THEN 1 ELSE 0 END AS has_summary
        FROM documents d
        LEFT JOIN document_summaries s ON s.document_id = d.id
        {where_sql}
        ORDER BY {order_col} {order_dir}, d.uploaded_at DESC
    """
    rows = conn.execute(sql, params).fetchall()
    return [_row_to_document_item(row) for row in rows]


def get_document_detail(
    conn: sqlite3.Connection,
    document_id: str,
) -> DocumentDetailResponse | None:
    """Fetch a single document's metadata and optional cached summary."""
    sql = """
        SELECT
            d.id, d.display_name, d.file_type, d.file_size_bytes,
            d.status, d.status_message, d.page_count, d.char_count, d.uploaded_at,
            s.summary_text, s.model_name, s.generated_at
        FROM documents d
        LEFT JOIN document_summaries s ON s.document_id = d.id
        WHERE d.id = ?
    """
    row = conn.execute(sql, (document_id,)).fetchone()
    if row is None:
        return None
    summary = (
        SummaryMeta(
            summary_text=row["summary_text"],
            model_name=row["model_name"],
            generated_at=row["generated_at"],
        )
        if row["summary_text"] is not None
        else None
    )
    return DocumentDetailResponse(
        id=row["id"],
        display_name=row["display_name"],
        file_type=row["file_type"],
        file_size_bytes=row["file_size_bytes"],
        status=row["status"],
        status_message=row["status_message"],
        page_count=row["page_count"],
        char_count=row["char_count"],
        uploaded_at=row["uploaded_at"],
        summary=summary,
    )


def delete_document(conn: sqlite3.Connection, document_id: str) -> str | None:
    """Delete a document (cascading chunks/FTS/summaries) and return stored_filename."""
    row = conn.execute(
        "SELECT stored_filename FROM documents WHERE id = ?",
        (document_id,),
    ).fetchone()
    if row is None:
        return None

    with conn:
        conn.execute("DELETE FROM documents WHERE id = ?", (document_id,))
    return str(row["stored_filename"])


def search_chunks_fts(
    conn: sqlite3.Connection,
    fts_query: str,
    *,
    max_rows: int = 250,
) -> list[sqlite3.Row]:
    """Search ready documents via FTS5 BM25 ranking."""
    sql = """
        SELECT
            d.id AS document_id,
            d.display_name,
            d.file_type,
            d.uploaded_at,
            dc.chunk_uid,
            dc.chunk_index,
            dc.page_number,
            dc.section_label,
            dc.content,
            bm25(chunks_fts) AS rank_score
        FROM chunks_fts
        JOIN document_chunks dc ON dc.id = chunks_fts.rowid
        JOIN documents d ON d.id = dc.document_id
        WHERE chunks_fts MATCH ? AND d.status = 'ready'
        ORDER BY rank_score ASC, d.uploaded_at DESC, dc.chunk_index ASC
        LIMIT ?
    """
    return conn.execute(sql, (fts_query, max_rows)).fetchall()


def search_document_chunks_fts(
    conn: sqlite3.Connection,
    document_id: str,
    fts_query: str,
    *,
    limit: int = 6,
) -> list[sqlite3.Row]:
    """Search passage chunks strictly within a single document via FTS5."""
    sql = """
        SELECT
            dc.chunk_uid,
            dc.chunk_index,
            dc.page_number,
            dc.section_label,
            dc.content,
            bm25(chunks_fts) AS rank_score
        FROM chunks_fts
        JOIN document_chunks dc ON dc.id = chunks_fts.rowid
        WHERE chunks_fts MATCH ? AND dc.document_id = ?
        ORDER BY rank_score ASC, dc.chunk_index ASC
        LIMIT ?
    """
    return conn.execute(sql, (fts_query, document_id, limit)).fetchall()


def get_chunks_by_document(conn: sqlite3.Connection, document_id: str) -> list[sqlite3.Row]:
    """Fetch all ordered passage chunks belonging to a single document."""
    sql = (
        "SELECT chunk_uid, chunk_index, page_number, section_label, content "
        "FROM document_chunks WHERE document_id = ? ORDER BY chunk_index ASC"
    )
    return conn.execute(sql, (document_id,)).fetchall()


def get_chunks_by_uids(
    conn: sqlite3.Connection, document_id: str, chunk_uids: list[str]
) -> list[sqlite3.Row]:
    """Fetch verified chunks by UID strictly scoped to document_id."""
    if not chunk_uids:
        return []
    placeholders = ", ".join("?" for _ in chunk_uids)
    sql = (
        "SELECT chunk_uid, chunk_index, page_number, section_label, content "
        f"FROM document_chunks WHERE document_id = ? AND chunk_uid IN ({placeholders}) "
        "ORDER BY chunk_index ASC"
    )
    return conn.execute(sql, [document_id, *chunk_uids]).fetchall()


def get_summary(conn: sqlite3.Connection, document_id: str) -> sqlite3.Row | None:
    """Fetch a cached document summary row if present."""
    sql = (
        "SELECT document_id, summary_text, model_name, generated_at "
        "FROM document_summaries WHERE document_id = ?"
    )
    return conn.execute(sql, (document_id,)).fetchone()


def upsert_summary(
    conn: sqlite3.Connection,
    *,
    document_id: str,
    summary_text: str,
    model_name: str | None,
    generated_at: str,
) -> None:
    """Insert or replace a cached summary for a document."""
    sql = """
        INSERT INTO document_summaries (document_id, summary_text, model_name, generated_at)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(document_id) DO UPDATE SET
            summary_text = excluded.summary_text,
            model_name = excluded.model_name,
            generated_at = excluded.generated_at
    """
    with conn:
        conn.execute(sql, (document_id, summary_text, model_name, generated_at))
