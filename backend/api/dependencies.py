"""FastAPI dependency providers for settings, SQLite connections, and AIService."""

import sqlite3
from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, Request

from backend.ai.base import AIService
from backend.ai.factory import get_ai_service
from backend.core.config import Settings
from backend.db.database import get_connection


def get_settings_dep(request: Request) -> Settings:
    """Return application Settings stored on FastAPI app state."""
    return request.app.state.settings


def get_db_dep(
    settings: Annotated[Settings, Depends(get_settings_dep)],
) -> Iterator[sqlite3.Connection]:
    """Yield a SQLite connection per request and ensure it closes cleanly."""
    conn = get_connection(settings.database_path)
    try:
        yield conn
    finally:
        conn.close()


def get_ai_service_dep(
    settings: Annotated[Settings, Depends(get_settings_dep)],
) -> AIService:
    """Provide the configured AIService implementation."""
    return get_ai_service(settings)
