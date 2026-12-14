"""FastAPI route for library-wide FTS5 keyword search."""

import sqlite3
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from backend.api.dependencies import get_db_dep
from backend.schemas.search import SearchResponse
from backend.services import search_service

router = APIRouter(tags=["search"])


@router.get("/search", response_model=SearchResponse)
def search_documents_endpoint(
    db: Annotated[sqlite3.Connection, Depends(get_db_dep)],
    q: Annotated[str, Query(min_length=1, max_length=1000)],
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
) -> SearchResponse:
    """Search extracted content across all ready documents."""
    return search_service.search_documents(db, q, limit=limit)
