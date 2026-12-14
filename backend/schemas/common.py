"""Shared Pydantic v2 API response schemas."""

from pydantic import BaseModel


class ErrorResponse(BaseModel):
    """Standardized error payload returned by all 4xx and 5xx handlers."""

    detail: str
    error_code: str


class HealthResponse(BaseModel):
    """Service availability and AI configuration status response."""

    status: str
    ai_configured: bool
