"""Shared pytest fixtures for offline unit and integration testing."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def temp_workspace(tmp_path: Path) -> tuple[Path, Path]:
    """Return isolated temporary database path and upload directory."""
    db_path = tmp_path / "data" / "test_documind.db"
    upload_dir = tmp_path / "uploads"
    db_path.parent.mkdir(parents=True, exist_ok=True)
    upload_dir.mkdir(parents=True, exist_ok=True)
    return db_path, upload_dir


@pytest.fixture()
def test_settings(temp_workspace: tuple[Path, Path]):
    """Build isolated Settings instance backed by temporary directories."""
    from backend.core.config import Settings

    db_path, upload_dir = temp_workspace
    return Settings(
        ai_provider="mock",
        ai_api_key="test-key",
        ai_base_url="https://example.invalid/v1",
        ai_model="mock-model",
        ai_timeout_seconds=30,
        database_path=db_path,
        upload_dir=upload_dir,
        max_upload_bytes=10_485_760,
        cors_origins=["http://localhost:5173"],
    )


@pytest.fixture()
def db_connection(test_settings):
    """Provide an initialized SQLite connection for isolated tests."""
    from backend.db.database import get_connection, init_database

    init_database(test_settings.database_path)
    conn = get_connection(test_settings.database_path)
    try:
        yield conn
    finally:
        conn.close()


@pytest.fixture()
def mock_ai_service():
    """Return deterministic offline MockAIService instance."""
    from backend.ai.mock_ai import MockAIService

    return MockAIService()


@pytest.fixture()
def client(test_settings, mock_ai_service) -> Iterator[TestClient]:
    """Provide FastAPI TestClient wired to temp storage and MockAIService."""
    from backend.api.dependencies import get_ai_service_dep, get_settings_dep
    from backend.main import create_app

    app = create_app(settings=test_settings)
    app.dependency_overrides[get_settings_dep] = lambda: test_settings
    app.dependency_overrides[get_ai_service_dep] = lambda: mock_ai_service
    with TestClient(app) as test_client:
        yield test_client
