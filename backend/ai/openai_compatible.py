"""Provider-agnostic OpenAI-compatible HTTP adapter for AIService."""

import json

import httpx

from backend.ai.base import AIQAOutput, AISummaryOutput, ChunkInput
from backend.ai.prompts import build_qa_messages, build_summary_messages
from backend.core.config import Settings
from backend.core.exceptions import AIProviderError, AITimeoutError


def _extract_json_content(raw_text: str) -> dict:
    """Parse JSON content from a chat completion string, stripping optional code fences."""
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        cleaned = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:]).strip()
    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise AIProviderError("AI provider returned malformed JSON output.") from exc
    if not isinstance(parsed, dict):
        raise AIProviderError("AI provider response payload was not a JSON object.")
    return parsed


class OpenAICompatibleAIService:
    """HTTP adapter supporting OpenAI-compatible chat completion APIs."""

    def __init__(self, settings: Settings) -> None:
        """Initialize adapter with timeout and endpoint configuration from Settings."""
        self._base_url = settings.ai_base_url.rstrip("/")
        self._api_key = settings.ai_api_key
        self._model = settings.ai_model
        self._timeout = float(settings.ai_timeout_seconds)

    async def _post_chat_completion(self, messages: list[dict[str, str]]) -> dict:
        """Send chat completion request enforcing configured timeout and secret safety."""
        url = f"{self._base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self._model,
            "messages": messages,
            "temperature": 0.1,
            "response_format": {"type": "json_object"},
        }
        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                response = await client.post(url, headers=headers, json=payload)
        except httpx.TimeoutException as exc:
            raise AITimeoutError(
                f"AI request timed out after {int(self._timeout)} seconds."
            ) from exc
        except httpx.HTTPError as exc:
            raise AIProviderError("Unable to reach the configured AI provider.") from exc

        if response.status_code >= 400:
            raise AIProviderError(
                f"AI provider rejected the request (status {response.status_code})."
            )
        return self._parse_completion_response(response)

    @staticmethod
    def _parse_completion_response(response: httpx.Response) -> dict:
        """Extract and validate JSON message content from provider response."""
        try:
            body = response.json()
            content = body["choices"][0]["message"]["content"]
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise AIProviderError("AI provider returned an unexpected response structure.") from exc
        return _extract_json_content(str(content))

    async def summarize_document(
        self,
        document_name: str,
        passages: list[ChunkInput],
    ) -> AISummaryOutput:
        """Generate a grounded summary for the supplied document passages."""
        messages = build_summary_messages(document_name, passages)
        data = await self._post_chat_completion(messages)
        summary_text = str(data.get("summary_text", "")).strip()
        if not summary_text:
            raise AIProviderError("AI provider returned an empty summary.")
        return AISummaryOutput(summary_text=summary_text, model_name=self._model)

    async def answer_question(
        self,
        document_name: str,
        question: str,
        passages: list[ChunkInput],
    ) -> AIQAOutput:
        """Generate a grounded answer and cited chunk UIDs for a single document."""
        messages = build_qa_messages(document_name, question, passages)
        data = await self._post_chat_completion(messages)
        answer = str(data.get("answer", "")).strip()
        sufficient = bool(data.get("sufficient_information", False))
        raw_uids = data.get("cited_chunk_uids", [])
        cited_uids = [str(uid) for uid in raw_uids] if isinstance(raw_uids, list) else []
        if not answer:
            raise AIProviderError("AI provider returned an empty answer.")
        return AIQAOutput(
            answer=answer,
            sufficient_information=sufficient,
            cited_chunk_uids=cited_uids,
        )
