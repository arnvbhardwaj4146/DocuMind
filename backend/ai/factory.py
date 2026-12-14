"""Factory selecting the active AIService implementation from configuration."""

from backend.ai.base import AIService
from backend.ai.mock_ai import MockAIService, UnconfiguredAIService
from backend.ai.openai_compatible import OpenAICompatibleAIService
from backend.core.config import Settings


def get_ai_service(settings: Settings) -> AIService:
    """Return the configured AIService, allowing startup without AI_API_KEY."""
    if settings.ai_provider.lower() == "mock":
        return MockAIService()
    if not settings.ai_configured:
        return UnconfiguredAIService()
    return OpenAICompatibleAIService(settings)
