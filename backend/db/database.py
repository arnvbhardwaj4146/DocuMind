"""SQLite connection management and idempotent schema initialization."""

import sqlite3
from pathlib import Path

SCHEMA_PATH = Path(__file__).with_name("schema.sql")


def get_connection(database_path: Path) -> sqlite3.Connection:
    """Open a SQLite connection with Row factory and foreign key enforcement enabled."""
    database_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(database_path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_database(database_path: Path, upload_dir: Path | None = None) -> None:
    """Create runtime directories and apply the SQLite schema idempotently."""
    database_path.parent.mkdir(parents=True, exist_ok=True)
    if upload_dir is not None:
        upload_dir.mkdir(parents=True, exist_ok=True)

    schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
    conn = get_connection(database_path)
    try:
        conn.executescript(schema_sql)
        conn.commit()
    finally:
        conn.close()
