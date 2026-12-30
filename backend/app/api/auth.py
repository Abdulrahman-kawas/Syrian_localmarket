"""Sections 5 and 18.1: getting in."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Request, status

from app.api.deps import Db
from app.core.email import email_key
from app.core.rate_limit import account_attempt, network
from app.core.text import normalize_phone
from app.schemas.accounts import (
    CodeSent,
    EmailCodeSent,
    EmailStartIn,
    EmailVerifyIn,
    ForgotIn,
    ForgotOut,
    GoogleIn,
    LoginIn,
    RefreshIn,
    ResendIn,
    ResetIn,
    SignupIn,
    Tokens,
    VerifyIn,
)
from app.services import accounts, sign_in

router = APIRouter(prefix="/auth", tags=["accounts"])


def _same_account(identifier: str) -> str:
    """One budget however the number or address is written."""
    return email_key(identifier) if "@" in identifier else normalize_phone(identifier) or identifier


def _email_attempt(request: Request, address: str) -> str:
    """The budget is per network too, so that nobody can use up somebody else's."""
    here = network(request)
    account_attempt(request, f"{email_key(address)}|{here}")
    return here


@router.post("/google", response_model=Tokens)
def google(data: GoogleIn, request: Request, db: Db) -> Any:
    account_attempt(request)
    return sign_in.with_google(db, data)


@router.post("/email/start", status_code=status.HTTP_202_ACCEPTED, response_model=EmailCodeSent)
def email_start(data: EmailStartIn, request: Request, db: Db) -> Any:
    here = _email_attempt(request, data.email)
    return sign_in.start(db, data.email, data.locale, here)


@router.post("/email/verify", response_model=Tokens)
def email_verify(data: EmailVerifyIn, request: Request, db: Db) -> Any:
    here = _email_attempt(request, data.email)
    return sign_in.with_code(db, data, here)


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
