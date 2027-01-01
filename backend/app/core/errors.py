"""The one error shape of the API (docs/CONTRACT.md section 1)."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import TimeoutError as PoolTimeout
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.logging import get_logger

logger = get_logger("app.errors")

# Every code a client may meet, with its status. An unknown code is a bug, so AppError
# looks its status up here instead of taking one.
STATUS: dict[str, int] = {
    "BAD_REQUEST": 400,
    "UNAUTHORIZED": 401,
    "INVALID_CREDENTIALS": 401,
    "REFRESH_INVALID": 401,
    "GOOGLE_REFUSED": 401,
    "FORBIDDEN": 403,
    "NOT_VERIFIED": 403,
    "ACCOUNT_SUSPENDED": 403,
    "BLOCKED": 403,
    "CHAT_NOT_OPEN": 403,
    "CHAT_CLOSED": 403,
    "VERIFICATION_REQUIRED": 403,
    "NOT_FOUND": 404,
    "ALREADY_TAKEN": 409,
    "NOT_ENOUGH_LEFT": 409,
    "LISTING_CLOSED": 409,
    "OWN_LISTING": 409,
    "ALREADY_CLAIMED": 409,
    "FREE_LIMIT": 409,
    "CLAIM_LIMIT": 409,
    "FREE_COOLDOWN": 409,
    "FREE_PAUSED": 409,
    "HOME_CLAIMS_PAUSED": 409,
    "AWAITING_GIVER": 409,
    "INVALID_STATE": 409,
    "ALREADY_COMPLETED": 409,
    "ALREADY_SENT": 409,
    "HAS_LIVE_CLAIMS": 409,
    "PAID_PORTIONS": 409,
    "PAID_LIMIT": 409,
    "SHOP_NOT_VERIFIED": 409,
    "WAIT_LIMIT": 409,
    "WAIT_FULL": 409,
    "FOLLOW_LIMIT": 409,
    "LISTING_LIMIT": 409,
    "PHONE_TAKEN": 409,
    "EMAIL_TAKEN": 409,
    "ALREADY_PENDING": 409,
    "NAME_NEEDED": 409,
    "TAP_DISABLED": 409,
    "TYPE_DISABLED": 409,
    "PICKUP_CODE_DISABLED": 409,
    "PICKUP_CODE_LOCKED": 409,
    "HOLD_EXPIRED": 410,
    "TILES_EXPIRED": 410,
    "CODE_EXPIRED": 410,
    "FILE_TOO_LARGE": 413,
    "UNSUPPORTED_MEDIA": 415,
    "VALIDATION_ERROR": 422,
    "WRONG_CODE": 422,
    "QR_INVALID": 422,
    "QR_OTHER_CLAIM": 422,
    "PAST_USE_BY": 422,
    "DISCOUNT_TOO_SMALL": 422,
    "COUNTRY_NOT_SUPPORTED": 422,
    "ALIAS_NOT_ALLOWED": 422,
    "RATE_LIMITED": 429,
    "ALIAS_TOO_SOON": 429,
    "INTERNAL_ERROR": 500,
    "FEATURE_OFF": 501,
    "SERVICE_UNAVAILABLE": 503,
    "GOOGLE_UNREACHABLE": 503,
}
_BY_STATUS = {
    400: "BAD_REQUEST",
    401: "UNAUTHORIZED",
    403: "FORBIDDEN",
    404: "NOT_FOUND",
    413: "FILE_TOO_LARGE",
    415: "UNSUPPORTED_MEDIA",
    503: "SERVICE_UNAVAILABLE",
}


class AppError(Exception):
    """A refusal the client can act on. ``details`` values must be JSON-ready."""

    def __init__(
        self,
        code: str,
        message: str | None = None,
        *,
        headers: dict[str, str] | None = None,
        **details: Any,
    ) -> None:
        self.code = code
        self.status_code = STATUS[code]
        self.message = message or code.replace("_", " ").capitalize()
        self.details = details
        self.headers = headers
        super().__init__(self.message)


def invalid(field: str, issue: str) -> AppError:
    return AppError("VALIDATION_ERROR", "Invalid input", field=field, issue=issue)


def body(code: str, message: str, details: dict[str, Any] | None = None) -> dict[str, Any]:
    return {"error": {"code": code, "message": message, "details": details or {}}}


def _field(location: tuple[int | str, ...]) -> str:
    return ".".join(str(part) for part in location if part not in ("body", "query", "path"))


def register_error_handlers(app: FastAPI) -> None:
    """Attach handlers that return the error envelope for all failures."""

    @app.exception_handler(AppError)
    async def _app_error(_: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            body(exc.code, exc.message, exc.details), exc.status_code, headers=exc.headers
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        code = _BY_STATUS.get(exc.status_code, "BAD_REQUEST")
        message = exc.detail if isinstance(exc.detail, str) else "Request failed"
        return JSONResponse(body(code, message), exc.status_code, headers=exc.headers)

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, exc: RequestValidationError) -> JSONResponse:
        first = exc.errors()[0] if exc.errors() else {}
        details = {"field": _field(first.get("loc", ())), "issue": first.get("msg", "invalid")}
        return JSONResponse(body("VALIDATION_ERROR", "Invalid input", details), 422)

    @app.exception_handler(PoolTimeout)
    async def _busy(_: Request, exc: PoolTimeout) -> JSONResponse:
        logger.warning("no_free_connection")
        busy = body("SERVICE_UNAVAILABLE", "Service unavailable")
        return JSONResponse(busy, 503, headers={"Retry-After": "3"})

    @app.exception_handler(Exception)
    async def _unexpected(_: Request, exc: Exception) -> JSONResponse:
        # Never leak stack traces to clients; log server-side only.
        logger.error("unhandled_exception", exc_info=exc)
        return JSONResponse(body("INTERNAL_ERROR", "An unexpected error occurred"), 500)
