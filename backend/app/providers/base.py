"""What every adapter shares: one error type and one pooled HTTP client."""

from __future__ import annotations

from functools import lru_cache
from typing import Any

import httpx

DEFAULT_TIMEOUT_SECONDS = 8.0


class ProviderError(Exception):
    """An outside service failed. The message is for logs, never for people."""


@lru_cache
def http_client() -> httpx.Client:
    """Shared client: reuses TLS connections and never follows redirects."""
    return httpx.Client(timeout=httpx.Timeout(DEFAULT_TIMEOUT_SECONDS, connect=4.0))


def request_json(
    client: httpx.Client, service: str, method: str, url: str, **kwargs: Any
) -> dict[str, Any]:
    """Send a request and return the JSON object, or raise ProviderError.

    The error carries the service name and status only: URLs may hold keys, and bodies
    may echo a phone number back.
    """
    try:
        response = client.request(method, url, **kwargs)
        response.raise_for_status()
        payload = response.json() if response.content else {}
    except httpx.HTTPStatusError as exc:
        raise ProviderError(f"{service} answered {exc.response.status_code}") from None
    except httpx.HTTPError as exc:
        raise ProviderError(f"{service} unreachable: {type(exc).__name__}") from None
    except ValueError:
        raise ProviderError(f"{service} did not answer with JSON") from None
    if isinstance(payload, list):
        return {"items": payload}
    if not isinstance(payload, dict):
        raise ProviderError(f"{service} answered with an unexpected shape")
    return payload
