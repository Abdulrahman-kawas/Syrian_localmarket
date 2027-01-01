"""The chat completions format of OpenAI, which other services speak as well."""

from __future__ import annotations

import base64
import json
from typing import Any

import httpx

from app.providers.ai import MAX_TOKENS
from app.providers.base import ProviderError, http_client, request_json


class OpenAiFormat:
    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        timeout: float,
        base_url: str,
        client: httpx.Client | None = None,
    ) -> None:
        self._url = f"{base_url.rstrip('/')}/chat/completions"
        self._headers = {"Authorization": f"Bearer {api_key}"}
        self._model = model
        self._timeout = timeout
        self._client = client or http_client()

    def fill(
        self, *, rules: str, question: str, picture: bytes, form: dict[str, Any]
    ) -> dict[str, Any]:
        address = f"data:image/jpeg;base64,{base64.b64encode(picture).decode()}"
        answer = request_json(
            self._client,
            "The AI service",
            "POST",
            self._url,
            headers=self._headers,
            timeout=self._timeout,
            json={
                "model": self._model,
                "max_completion_tokens": MAX_TOKENS,
                "messages": [
                    {"role": "system", "content": rules},
                    {
                        "role": "user",
                        "content": [
                            {"type": "image_url", "image_url": {"url": address}},
                            {"type": "text", "text": question},
                        ],
                    },
                ],
                "response_format": {
                    "type": "json_schema",
                    "json_schema": {"name": "form", "strict": True, "schema": form},
                },
            },
        )
        try:
            choice = answer["choices"][0]
            if choice["finish_reason"] != "stop" or choice["message"].get("refusal"):
                raise ProviderError(f"The AI service stopped: {choice['finish_reason']}")
            filled = json.loads(choice["message"]["content"])
        except (KeyError, IndexError, TypeError, ValueError, AttributeError):
            raise ProviderError("The AI service answered with an unexpected shape") from None
        if not isinstance(filled, dict):
            raise ProviderError("The AI service answered with an unexpected shape")
        return filled
