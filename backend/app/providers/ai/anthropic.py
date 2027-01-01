"""The Messages API of Anthropic, version 2026-10-21."""

from __future__ import annotations

import base64
import json
from typing import Any

import httpx

from app.providers.ai import MAX_TOKENS
from app.providers.base import ProviderError, http_client, request_json

_URL = "https://api.anthropic.com/v1/messages"
_VERSION = "2026-10-21"


class AnthropicAi:
    def __init__(
        self, *, api_key: str, model: str, timeout: float, client: httpx.Client | None = None
    ) -> None:
        self._headers = {"x-api-key": api_key, "anthropic-version": _VERSION}
        self._model = model
        self._timeout = timeout
        self._client = client or http_client()

    def fill(
        self, *, rules: str, question: str, picture: bytes, form: dict[str, Any]
    ) -> dict[str, Any]:
        source = {
            "type": "base64",
            "media_type": "image/jpeg",
            "data": base64.b64encode(picture).decode(),
        }
        answer = request_json(
            self._client,
            "Anthropic",
            "POST",
            _URL,
            headers=self._headers,
            timeout=self._timeout,
            json={
                "model": self._model,
                "max_tokens": MAX_TOKENS,
                "system": rules,
                "messages": [
                    {
                        "role": "user",
                        "content": [
                            {"type": "image", "source": source},
                            {"type": "text", "text": question},
                        ],
                    }
                ],
                "output_config": {
                    "effort": "low",
                    "format": {"type": "json_schema", "schema": form},
                },
            },
        )
        # Also with status 200: declined, cut off, or not in the shape that was asked for.
        if answer.get("stop_reason") != "end_turn":
            raise ProviderError(f"Anthropic stopped: {answer.get('stop_reason')}")
        try:
            # Whatever it thought comes in blocks of its own and is left out.
            text = "".join(b["text"] for b in answer["content"] if b["type"] == "text")
            filled = json.loads(text)
        except (KeyError, TypeError, ValueError):
            raise ProviderError("Anthropic answered with an unexpected shape") from None
        if not isinstance(filled, dict):
            raise ProviderError("Anthropic answered with an unexpected shape")
        return filled
