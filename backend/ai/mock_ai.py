"""Deterministic offline mock and unconfigured guard implementations of AIService."""

import re

from backend.ai.base import AIQAOutput, AISummaryOutput, ChunkInput
from backend.core.exceptions import AINotConfiguredError

_STOPWORDS = frozenset(
    {"a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "how", "in", "is", "it",
     "of", "on", "or", "that", "the", "this", "to", "was", "what", "when", "where", "which", "who"}
)


class UnconfiguredAIService:
    """Guard service used when AI_API_KEY is empty so non-AI features still run."""

    async def summarize_document(
        self,
        document_name: str,
        passages: list[ChunkInput],
    ) -> AISummaryOutput:
        """Raise AINotConfiguredError when summarization is requested without credentials."""
        raise AINotConfiguredError(
            "AI service is not configured. Set AI_API_KEY in .env to generate summaries."
        )

    async def answer_question(
        self,
        document_name: str,
        question: str,
        passages: list[ChunkInput],
    ) -> AIQAOutput:
        """Raise AINotConfiguredError when Q&A is requested without credentials."""
        raise AINotConfiguredError(
            "AI service is not configured. Set AI_API_KEY in .env to ask questions."
        )


class MockAIService:
    """Deterministic offline AIService implementation for unit and integration tests."""

    model_name: str = "mock-model"

    async def summarize_document(
        self,
        document_name: str,
        passages: list[ChunkInput],
    ) -> AISummaryOutput:
        """Return a deterministic grounded summary derived from the first passages."""
        preview = " ".join(chunk.content.strip() for chunk in passages[:2]).strip()
        excerpt = preview[:220] + ("..." if len(preview) > 220 else "")
        return AISummaryOutput(
            summary_text=f"Summary of {document_name}: {excerpt}",
            model_name=self.model_name,
        )

    async def answer_question(
        self,
        document_name: str,
        question: str,
        passages: list[ChunkInput],
    ) -> AIQAOutput:
        """Return a grounded answer citing the best-matching passage or insufficient info."""
        tokens = [
            tok for tok in re.findall(r"[a-z0-9]+", question.lower()) if tok not in _STOPWORDS
        ]
        best_chunk: ChunkInput | None = None
        best_score = 0
        for chunk in passages:
            lowered = chunk.content.lower()
            score = sum(1 for tok in tokens if tok in lowered)
            if score > best_score:
                best_score = score
                best_chunk = chunk

        if best_chunk is None or best_score == 0:
            return AIQAOutput(
                answer=(
                    "The selected document does not contain sufficient information "
                    "to answer this question."
                ),
                sufficient_information=False,
                cited_chunk_uids=[],
            )

        snippet = best_chunk.content.strip()[:200]
        return AIQAOutput(
            answer=f"Based on {document_name}: {snippet}",
            sufficient_information=True,
            cited_chunk_uids=[best_chunk.chunk_uid],
        )
