"""Section 5: getting in."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Request, status

from app.api.deps import Db
from app.core.rate_limit import account_attempt
from app.core.text import normalize_phone
from app.schemas.accounts import (
    CodeSent,
    ForgotIn,
    ForgotOut,
    LoginIn,
    RefreshIn,
    ResendIn,
    ResetIn,
    SignupIn,
    Tokens,
    VerifyIn,
)
from app.services import accounts

router = APIRouter(prefix="/auth", tags=["accounts"])


def _same_account(identifier: str) -> str:
    """One budget however the number is written."""
    return normalize_phone(identifier) or identifier.strip().lower()


@router.post("/signup", status_code=status.HTTP_201_CREATED, response_model=CodeSent)
def signup(data: SignupIn, request: Request, db: Db) -> Any:
    account_attempt(request, _same_account(data.phone))
    return accounts.signup(db, data)


@router.post("/resend", response_model=CodeSent)
def resend(data: ResendIn, request: Request, db: Db) -> Any:
    account_attempt(request, data.user_id)
    return accounts.resend(db, data.user_id)


@router.post("/verify", response_model=Tokens)
def verify(data: VerifyIn, request: Request, db: Db) -> Any:
    account_attempt(request, data.user_id)
    return accounts.verify(db, data.user_id, data.code)


@router.post("/login", response_model=Tokens)
def login(data: LoginIn, request: Request, db: Db) -> Any:
    account_attempt(request, _same_account(data.identifier))
    return accounts.login(db, data.identifier, data.password)


@router.post("/refresh", response_model=Tokens)
def refresh(data: RefreshIn, db: Db) -> Any:
    return accounts.refresh(db, data.refresh_token)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(data: RefreshIn, db: Db) -> None:
    accounts.logout(db, data.refresh_token)


@router.post("/password/forgot", status_code=status.HTTP_202_ACCEPTED, response_model=ForgotOut)
def forgot(data: ForgotIn, request: Request, db: Db) -> Any:
    account_attempt(request, _same_account(data.identifier))
    return accounts.forgot(db, data.identifier)


@router.post("/password/reset", status_code=status.HTTP_204_NO_CONTENT)
def reset(data: ResetIn, request: Request, db: Db) -> None:
    account_attempt(request, _same_account(data.identifier))
    accounts.reset_password(db, data.identifier, data.code, data.new_password)
