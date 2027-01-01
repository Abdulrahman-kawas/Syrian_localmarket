"""A model that reads a picture or a sentence and fills in a form. It advises; a person decides."""

from __future__ import annotations

from functools import lru_cache
from typing import Any, Protocol

from app.core.config import settings

# Room for the answer and for whatever the model thinks before it. The forms are short.
MAX_TOKENS = 2048


class Ai(Protocol):
    def fill(
        self, *, rules: str, question: str, form: dict[str, Any], picture: bytes | None = None
    ) -> dict[str, Any]:
        """Answer ``question``, about a JPEG if there is one, in the shape of ``form``, a
        JSON schema.

        Raises ProviderError when the service fails, declines, or stops half-way."""
        ...


@lru_cache
def ai() -> Ai | None:
    if settings.ai_provider == "anthropic":
        from app.providers.ai.anthropic import AnthropicAi

        return AnthropicAi(
            api_key=settings.anthropic_api_key,
            model=settings.ai_model,
            timeout=settings.ai_timeout_seconds,
        )
    if settings.ai_provider == "openai":
        from app.providers.ai.openai import OpenAiFormat

        return OpenAiFormat(
            api_key=settings.openai_api_key,
            model=settings.ai_model,
            timeout=settings.ai_timeout_seconds,
            base_url=settings.openai_base_url,
        )
    return None
