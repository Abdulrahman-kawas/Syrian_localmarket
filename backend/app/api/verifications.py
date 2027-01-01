"""Section 14.3: asking to be verified, and deciding about it."""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, status

from app.api.deps import Admin, Caller, Db
from app.core.pages import Cursor, Limit, Page
from app.reference import VerificationState
from app.schemas.admin import AdminProvider, AdminUser, ReasonIn
from app.schemas.verification import (
    AdminVerification,
    DecisionIn,
    VerificationIn,
    VerificationOut,
)
from app.services import checks

router = APIRouter(tags=["verification"])


@router.post("/verifications", status_code=status.HTTP_201_CREATED, response_model=VerificationOut)
def post_verification(data: VerificationIn, user: Caller, db: Db) -> Any:
    return checks.submit(db, user, data)


@router.get("/verifications/mine", response_model=list[VerificationOut])
def get_my_verifications(user: Caller, db: Db) -> Any:
    return checks.mine(db, user)


@router.get("/admin/verifications", response_model=Page[AdminVerification])
def get_verifications(
    who: Admin,
    db: Db,
    state: VerificationState = "pending",
    limit: Limit = 20,
    cursor: Cursor = None,
) -> Any:
    return checks.search(db, who, state, limit, cursor)


@router.post("/admin/verifications/{verification_id}/decide", response_model=AdminVerification)
def decide(verification_id: uuid.UUID, data: DecisionIn, who: Admin, db: Db) -> Any:
    return checks.decide(db, who, verification_id, data.approve, data.reason)


@router.post("/admin/providers/{provider_id}/unverify", response_model=AdminProvider)
def unverify_provider(provider_id: uuid.UUID, data: ReasonIn, who: Admin, db: Db) -> Any:
    return checks.unverify_provider(db, who, provider_id, data.reason)


@router.post("/admin/users/{user_id}/unverify", response_model=AdminUser)
def unverify_user(user_id: uuid.UUID, data: ReasonIn, who: Admin, db: Db) -> Any:
    return checks.unverify_user(db, who, user_id, data.reason)
