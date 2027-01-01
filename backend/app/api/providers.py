"""Section 6: businesses and their staff."""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, status

from app.api.deps import Caller, Db
from app.schemas.catalog import MemberIn, MemberOut, ProviderIn, ProviderOut, ProviderPatch
from app.services import providers

router = APIRouter(prefix="/providers", tags=["providers"])


@router.post("", status_code=status.HTTP_201_CREATED, response_model=ProviderOut)
def post_provider(data: ProviderIn, user: Caller, db: Db) -> Any:
    return providers.create(db, user, data)


@router.get("/{provider_id}", response_model=ProviderOut)
def get_provider(provider_id: uuid.UUID, viewer: Caller, db: Db) -> Any:
    return providers.describe(db, providers.get(db, provider_id), viewer)


@router.patch("/{provider_id}", response_model=ProviderOut)
def patch_provider(provider_id: uuid.UUID, patch: ProviderPatch, user: Caller, db: Db) -> Any:
    return providers.edit(db, provider_id, user, patch)


@router.get("/{provider_id}/members", response_model=list[MemberOut])
def get_members(provider_id: uuid.UUID, user: Caller, db: Db) -> Any:
    return providers.members(db, provider_id, user)


@router.post(
    "/{provider_id}/members", status_code=status.HTTP_201_CREATED, response_model=MemberOut
)
def post_member(provider_id: uuid.UUID, data: MemberIn, user: Caller, db: Db) -> Any:
    return providers.add_member(db, provider_id, user, phone=data.phone, email=data.email)


@router.delete("/{provider_id}/members/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_member(provider_id: uuid.UUID, user_id: uuid.UUID, user: Caller, db: Db) -> None:
    providers.remove_member(db, provider_id, user, user_id)
