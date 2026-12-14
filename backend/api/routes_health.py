"""Health check endpoint reporting service readiness and AI config status."""

import sqlite3
from typing import Annotated

from fastapi import APIRouter, Depends

from backend.api.dependencies import get_db_dep, get_settings_dep
from backend.core.config import Settings
from backend.schemas.common import HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health_check(
    settings: Annotated[Settings, Depends(get_settings_dep)],
    db: Annotated[sqlite3.Connection, Depends(get_db_dep)],
) -> HealthResponse:
    """Verify database connectivity and report whether AI credentials are configured."""
    db.execute("SELECT 1").fetchone()
    return HealthResponse(status="ok", ai_configured=settings.ai_configured)
