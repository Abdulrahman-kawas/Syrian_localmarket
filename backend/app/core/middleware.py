"""Small ASGI guards that run before any route."""

from __future__ import annotations

from collections.abc import Mapping
from contextvars import ContextVar

from fastapi import HTTPException, status
from starlette.datastructures import Headers
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.config import settings
from app.core.errors import body as error_body

# Scheme and host the caller used, for absolute image URLs.
request_base: ContextVar[str] = ContextVar("request_base", default="")


class RequestBase:
    """Remember how this API was addressed while one request is handled."""

    def __init__(self, app: ASGIApp) -> None:
        self._app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http":
            headers = Headers(scope=scope)
            scheme = scope.get("scheme", "http")
            forwarded = headers.get("x-forwarded-proto", "")
            if settings.proxy_hops and forwarded:
                scheme = "https" if forwarded.split(",")[-1].strip() == "https" else "http"
            request_base.set(f"{scheme}://{headers.get('host', 'localhost')}")
        await self._app(scope, receive, send)


class HostGuard(TrustedHostMiddleware):
    """Host allow-list, except for health probes, which call the container by address."""

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and scope["path"].startswith("/health/"):
            await self.app(scope, receive, send)
            return
        await super().__call__(scope, receive, send)


class BodyLimit:
    """Refuse oversized bodies while they arrive, before they fill memory or disk."""

    def __init__(
        self, app: ASGIApp, *, default_bytes: int, by_path: Mapping[str, int] | None = None
    ) -> None:
        self._app = app
        self._default = default_bytes
        self._by_path = dict(by_path or {})

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return
        limit = self._by_path.get(scope["path"], self._default)
        declared = dict(scope["headers"]).get(b"content-length", b"")
        if declared.isdigit() and int(declared) > limit:
            await JSONResponse(
                error_body(
                    "FILE_TOO_LARGE", "Request body too large", {"max_mb": limit // 1048576}
                ),
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                headers={"Connection": "close"},
            )(scope, receive, send)
            return

        received = 0

        async def counted() -> Message:
            # A chunked body declares no length, so count what really arrives.
            nonlocal received
            message = await receive()
            received += len(message.get("body", b""))
            if received > limit:
                raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "Request body too large")
            return message

        await self._app(scope, counted, send)
