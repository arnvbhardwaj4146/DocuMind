"""FastAPI routes for single-document AI summarization and question answering."""

import sqlite3
from typing import Annotated

from fastapi import APIRouter, Body, Depends

from backend.ai.base import AIService
from backend.api.dependencies import get_ai_service_dep, get_db_dep
from backend.schemas.ai import QARequest, QAResponse, SummaryRequest, SummaryResponse
from backend.services import qa_service

router = APIRouter(prefix="/documents", tags=["ai"])


@router.post("/{document_id}/summary", response_model=SummaryResponse)
async def summarize_document_endpoint(
    document_id: str,
    db: Annotated[sqlite3.Connection, Depends(get_db_dep)],
    ai_service: Annotated[AIService, Depends(get_ai_service_dep)],
    payload: Annotated[SummaryRequest | None, Body()] = None,
) -> SummaryResponse:
    """Generate a grounded summary or return the cached summary for a ready document."""
    force_refresh = payload.force_refresh if payload is not None else False
    return await qa_service.generate_or_get_summary(
        db,
        ai_service,
        document_id=document_id,
        force_refresh=force_refresh,
    )


@router.post("/{document_id}/qa", response_model=QAResponse)
async def ask_document_question_endpoint(
    document_id: str,
    payload: QARequest,
    db: Annotated[sqlite3.Connection, Depends(get_db_dep)],
    ai_service: Annotated[AIService, Depends(get_ai_service_dep)],
) -> QAResponse:
    """Answer a natural-language question strictly from the selected document."""
    return await qa_service.answer_document_question(
        db,
        ai_service,
        document_id=document_id,
        question=payload.question,
    )
