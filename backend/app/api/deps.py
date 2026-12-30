"""Who is calling, and the database session of the request.

Dependencies that only look at values are ``async``: a plain function would be sent to a
worker thread and back, which costs more than the function itself. Whatever asks the
database stays a plain function, so that it never blocks other requests.
"""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import Depends, Header, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.security import read_access_token
from app.db.session import get_db
from app.models import AuthSession, User

Db = Annotated[Session, Depends(get_db)]


def optional_user(request: Request, db: Db) -> User | None:
    """The signed-in person, or None for a visitor. A bad token is always an error."""
    header = request.headers.get("authorization")
    if not header:
        return None
    scheme, _, token = header.partition(" ")
    claims = read_access_token(token.strip()) if scheme.lower() == "bearer" else None
    if claims is None:
        raise AppError("UNAUTHORIZED")
    row = db.execute(
        select(User, AuthSession.revoked_at)
        .join(AuthSession, AuthSession.user_id == User.id)
        .where(User.id == claims.user_id, AuthSession.id == claims.session_id)
    ).first()
    if row is None or row.revoked_at or row.User.deleted_at:
        raise AppError("UNAUTHORIZED")
    user: User = row.User
    if user.suspended_at:
        raise AppError("ACCOUNT_SUSPENDED")
    return user


async def current_user(user: Annotated[User | None, Depends(optional_user)]) -> User:
    if user is None:
        raise AppError("UNAUTHORIZED")
    return user


async def admin_user(user: Annotated[User, Depends(current_user)]) -> User:
    if user.role != "admin":
        raise AppError("FORBIDDEN")
    return user


Viewer = Annotated[User | None, Depends(optional_user)]
Caller = Annotated[User, Depends(current_user)]
Admin = Annotated[User, Depends(admin_user)]


async def idempotency_key(idempotency_key: Annotated[str | None, Header()] = None) -> uuid.UUID:
    try:
        return uuid.UUID(idempotency_key or "")
    except ValueError:
        raise AppError("BAD_REQUEST", "Idempotency-Key must be a UUID") from None


async def device_id(x_device_id: Annotated[str | None, Header()] = None) -> uuid.UUID | None:
    """A random number per install. Anything unreadable is simply not recorded."""
    try:
        return uuid.UUID(x_device_id) if x_device_id else None
    except ValueError:
        return None


IdempotencyKey = Annotated[uuid.UUID, Depends(idempotency_key)]
DeviceId = Annotated[uuid.UUID | None, Depends(device_id)]
