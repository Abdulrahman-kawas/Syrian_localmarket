"""Section 14.3: being checked by an administrator."""

from __future__ import annotations

import uuid
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from app.core.types import Ts
from app.reference import VerificationState
from app.schemas.admin import AdminProvider, AdminUser
from app.schemas.common import Address, Image, Out, Point, text


class VerificationIn(BaseModel):
    provider_id: uuid.UUID | None = None
    register_no: Annotated[str, text(0, 40)] | None = None
    note: Annotated[str, text(0, 500)] | None = None
    media_ids: list[uuid.UUID] = Field(default_factory=list, max_length=4)


class VerificationOut(Out):
    id: uuid.UUID
    provider_id: uuid.UUID | None
    state: VerificationState
    reason: str | None
    submitted_at: Ts
    decided_at: Ts | None


class Move(Out):
    model_config = ConfigDict(extra="forbid", validate_by_name=True, validate_by_alias=True)

    start: Point = Field(alias="from")
    to: Point
    distance_m: int
    address: Address | None


class AdminVerification(VerificationOut):
    provider: AdminProvider | None
    user: AdminUser
    register_no: str | None
    note: str | None
    images: list[Image]
    # A verified business that wants to stand somewhere else; null for an ordinary request.
    move: Move | None


class DecisionIn(BaseModel):
    approve: bool
    reason: Annotated[str, text(2, 500)] | None = None
