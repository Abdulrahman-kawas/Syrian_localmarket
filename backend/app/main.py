"""FastAPI application entry point and factory."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.staticfiles import StaticFiles
from starlette.responses import Response
from starlette.types import Scope

from app import __version__
from app.api import api_router, health
from app.core.config import settings
from app.core.errors import register_error_handlers
from app.core.logging import configure_logging
from app.core.middleware import BodyLimit, HostGuard, RequestBase
from app.providers.storage import IMMUTABLE
from app.providers.storage.local import URL_PREFIX

_JSON_BODY_BYTES = 256 * 1024
_MULTIPART_OVERHEAD_BYTES = 64 * 1024


def create_app() -> FastAPI:
    configure_logging("DEBUG" if settings.app_debug else "INFO")

    app = FastAPI(
        title=f"{settings.app_name_en} API",
        version=__version__,
        description="Syrian food marketplace: discounted and free food near you.",
        docs_url="/docs" if not settings.is_production else None,
        redoc_url=None,
        openapi_url="/openapi.json" if not settings.is_production else None,
    )

    # The last one added runs first, so refusals below still carry CORS headers.
    app.add_middleware(
        BodyLimit,
        default_bytes=_JSON_BODY_BYTES,
        by_path={
            f"{settings.api_prefix}/media": settings.max_upload_size_bytes
            + _MULTIPART_OVERHEAD_BYTES
        },
    )
    app.add_middleware(RequestBase)
    app.add_middleware(HostGuard, allowed_hosts=settings.allowed_hosts)
    app.add_middleware(GZipMiddleware, minimum_size=1024, compresslevel=5)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_error_handlers(app)
    app.include_router(api_router, prefix=settings.api_prefix)

    app.include_router(health.router)
    app.include_router(health.router, prefix=settings.api_prefix, include_in_schema=False)

    if settings.storage_provider == "local":
        _mount_local_media(app)
    return app


class _MediaFiles(StaticFiles):
    """Uploaded images: names never repeat, so phones may cache them for ever."""

    async def get_response(self, path: str, scope: Scope) -> Response:
        response = await super().get_response(path, scope)
        if response.status_code in (200, 206, 304):
            response.headers["Cache-Control"] = IMMUTABLE
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response


def _mount_local_media(app: FastAPI) -> None:
    root = Path(settings.local_media_root)
    root.mkdir(parents=True, exist_ok=True)
    app.mount(URL_PREFIX, _MediaFiles(directory=str(root)), name="media")


app = create_app()
