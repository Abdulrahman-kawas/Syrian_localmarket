"""Sections 5 and 29: the account, its inbox, the shops it likes and its blocks."""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Request, status

from app.api.deps import Caller, Db
from app.core.pages import Cursor, Limit, Page
from app.core.rate_limit import account_attempt, network
from app.schemas.accounts import (
    BlockIn,
    BlockOut,
    DeleteMeIn,
    DeviceIn,
    Me,
    MePatch,
    NoticeOut,
    NoticesReadIn,
)
from app.schemas.alerts import Alerts, AlertsPatch
from app.schemas.common import Created
from app.services import accounts, alerts, blocks, notices, sign_in

router = APIRouter(tags=["accounts"])


@router.get("/users/me", response_model=Me)
def get_me(user: Caller, db: Db) -> Any:
    return accounts.me(db, user)


@router.patch("/users/me", response_model=Me)
def patch_me(patch: MePatch, user: Caller, db: Db) -> Any:
    return accounts.update_me(db, user, patch)


@router.delete("/users/me", status_code=status.HTTP_204_NO_CONTENT)
def delete_me(data: DeleteMeIn, user: Caller, request: Request, db: Db) -> None:
    account_attempt(request, user.id)
    if data.code is not None:
        sign_in.confirm_it_is_me(db, user, data.code, network(request))
    else:
        accounts.confirm_password(user, data.password or "")
    accounts.delete_me(db, user)


@router.put("/users/me/device", status_code=status.HTTP_204_NO_CONTENT)
def put_device(data: DeviceIn, user: Caller, db: Db) -> None:
    accounts.set_device(db, user, data.platform, data.token)


@router.get("/users/me/notices", response_model=Page[NoticeOut])
def get_notices(user: Caller, db: Db, limit: Limit = 20, cursor: Cursor = None) -> Any:
    return notices.search(db, user, limit, cursor)


@router.post("/users/me/notices/read", status_code=status.HTTP_204_NO_CONTENT)
def read_notices(data: NoticesReadIn, user: Caller, db: Db) -> None:
    notices.mark_read(db, user, data.up_to_id)


@router.get("/users/me/alerts", response_model=Alerts)
def get_alerts(user: Caller, db: Db) -> Any:
    return alerts.of(db, user)


@router.patch("/users/me/alerts", response_model=Alerts)
def patch_alerts(patch: AlertsPatch, user: Caller, db: Db) -> Any:
    return alerts.change(db, user, patch)


@router.put("/users/me/alerts/shops/{provider_id}", response_model=Alerts)
def put_alert_shop(provider_id: uuid.UUID, user: Caller, db: Db) -> Any:
    return alerts.follow(db, user, provider_id)


@router.delete("/users/me/alerts/shops/{provider_id}", response_model=Alerts)
def delete_alert_shop(provider_id: uuid.UUID, user: Caller, db: Db) -> Any:
    return alerts.unfollow(db, user, provider_id)


@router.get("/blocks", response_model=list[BlockOut])
def get_blocks(user: Caller, db: Db) -> Any:
    return blocks.mine(db, user)


@router.post("/blocks", status_code=status.HTTP_201_CREATED, response_model=Created)
def post_block(data: BlockIn, user: Caller, db: Db) -> Any:
    return blocks.add(db, user, data.claim_id, data.conversation_id)


@router.delete("/blocks/{block_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_block(block_id: uuid.UUID, user: Caller, db: Db) -> None:
    blocks.remove(db, user, block_id)
