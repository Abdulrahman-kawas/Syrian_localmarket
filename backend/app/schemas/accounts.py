"""Section 5: accounts."""

from __future__ import annotations

import uuid
from typing import Annotated, Any, Literal

from pydantic import BaseModel, EmailStr, Field, StringConstraints

from app.core.types import Digits, Ts
from app.reference import Channel, GovernorateCode, Locale, MemberRole, NoticeType, UserRole
from app.schemas.common import Name, Out

Password = Annotated[str, Field(min_length=8, max_length=128)]
Identifier = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=254)]


class SignupIn(BaseModel):
    first_name: Name
    last_name: Name
    phone: str = Field(max_length=40)
    email: EmailStr | None = None
    password: Password
    locale: Locale = "ar"
    channel: Channel


class CodeSent(Out):
    user_id: uuid.UUID
    channel: Channel
    expires_in: int
    resend_after: int
    dev_code: str | None


class ResendIn(BaseModel):
    user_id: uuid.UUID


class VerifyIn(BaseModel):
    user_id: uuid.UUID
    code: Digits


class LoginIn(BaseModel):
    identifier: Identifier
    password: str = Field(max_length=128)


class RefreshIn(BaseModel):
    refresh_token: str = Field(max_length=200)


class ForgotIn(BaseModel):
    identifier: Identifier


class ForgotOut(Out):
    expires_in: int
    dev_code: str | None


class ResetIn(BaseModel):
    identifier: Identifier
    code: Digits
    new_password: Password


class MyProvider(Out):
    id: uuid.UUID
    name: str | None
    kind: str
    role: MemberRole


class Me(Out):
    id: uuid.UUID
    first_name: str
    last_name: str
    phone: str | None
    phone_verified: bool
    email: str | None
    email_verified: bool
    locale: Locale
    governorate: str | None
    role: UserRole
    providers: list[MyProvider]
    live_claims: int
    completed_pickups: int
    completed_handovers: int
    free_paused_until: Ts | None
    home_claims_paused_until: Ts | None
    unread_notices: int
    unread_messages: int


class Tokens(Out):
    access_token: str
    expires_in: int
    refresh_token: str
    user: Me


class MePatch(BaseModel):
    first_name: Name | None = None
    last_name: Name | None = None
    locale: Locale | None = None
    governorate: GovernorateCode | None = None


class DeleteMeIn(BaseModel):
    password: str = Field(max_length=128)


class DeviceIn(BaseModel):
    platform: Literal["android", "ios"]
    token: str = Field(min_length=1, max_length=500)


class NoticeOut(Out):
    id: uuid.UUID
    type: NoticeType
    data: dict[str, Any]
    read: bool
    created_at: Ts


class NoticesReadIn(BaseModel):
    up_to_id: uuid.UUID


class BlockIn(BaseModel):
    claim_id: uuid.UUID | None = None
    conversation_id: uuid.UUID | None = None


class BlockOut(Out):
    id: uuid.UUID
    first_name: str
    created_at: Ts
