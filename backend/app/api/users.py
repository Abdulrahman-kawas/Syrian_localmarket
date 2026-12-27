"""Section 5: the account."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, status

from app.api.deps import Caller, Db
from app.schemas.accounts import DeleteMeIn, DeviceIn, Me, MePatch
from app.services import accounts

router = APIRouter(prefix="/users/me", tags=["accounts"])


@router.get("", response_model=Me)
def get_me(user: Caller, db: Db) -> Any:
    return accounts.me(db, user)


@router.patch("", response_model=Me)
def patch_me(patch: MePatch, user: Caller, db: Db) -> Any:
    return accounts.update_me(db, user, patch)


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
def delete_me(data: DeleteMeIn, user: Caller, db: Db) -> None:
    accounts.delete_me(db, user, data.password)


@router.put("/device", status_code=status.HTTP_204_NO_CONTENT)
def put_device(data: DeviceIn, user: Caller, db: Db) -> None:
    accounts.set_device(db, user, data.platform, data.token)
