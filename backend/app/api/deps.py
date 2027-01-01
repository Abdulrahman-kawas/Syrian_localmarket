"""Who is calling, and the database session of the request.

Dependencies that only look at values are ``async``: a plain function would be sent to a
worker thread and back, which costs more than the function itself. Whatever asks the
database stays a plain function, so that it never blocks other requests.
"""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import Depends, Header, Request
from sqlalchemy import bindparam, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.security import read_access_token
from app.db.session import get_db
from app.models import AuthSession, User

Db = Annotated[Session, Depends(get_db)]


# Asked with every request, so it is put together only once.
_WHO = (
    select(User, AuthSession.revoked_at)
    .join(AuthSession, AuthSession.user_id == User.id)
    .where(User.id == bindparam("person"), AuthSession.id == bindparam("session"))
)


def current_user(request: Request, db: Db) -> User:
    """The signed-in person. Without one, or with a bad token, UNAUTHORIZED."""
    scheme, _, token = request.headers.get("authorization", "").partition(" ")
    return _person(db, token.strip() if scheme.lower() == "bearer" else "")[0]


def who(db: Session, token: str) -> tuple[uuid.UUID, uuid.UUID]:
    """Person and session behind a token, for a live line, which has no headers."""
    user, session_id = _person(db, token)
    return user.id, session_id


def _person(db: Session, token: str) -> tuple[User, uuid.UUID]:
    claims = read_access_token(token)
    if claims is None:
        raise AppError("UNAUTHORIZED")
    row = db.execute(_WHO, {"person": claims.user_id, "session": claims.session_id}).first()
    if row is None or row.revoked_at or row.User.deleted_at:
        raise AppError("UNAUTHORIZED")
    user: User = row.User
    if user.suspended_at:
        raise AppError("ACCOUNT_SUSPENDED")
    return user, claims.session_id


def maybe_user(request: Request, db: Db) -> User | None:
    """For routes that anybody may ask and that say more to members. A token that has run
    out is refused all the same, so that the client gets a new one."""
    return current_user(request, db) if "authorization" in request.headers else None


async def admin_user(user: Annotated[User, Depends(current_user)]) -> User:
    if user.role != "admin":
        raise AppError("FORBIDDEN")
    return user


Caller = Annotated[User, Depends(current_user)]
MaybeCaller = Annotated[User | None, Depends(maybe_user)]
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
