"""Section 11: administration."""

from __future__ import annotations

import uuid
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Query
from fastapi import status as http

from app.api.deps import Admin, Db
from app.core.errors import AppError
from app.core.pages import Cursor, Limit, Page
from app.core.types import TsIn
from app.reference import GovernorateCode, ListingStatus, ReportKind, ReportStatus
from app.schemas.admin import (
    AdminProvider,
    AdminReport,
    AdminUser,
    AdminUserDetail,
    AuditOut,
    CustodyEventOut,
    Hits,
    JobOut,
    Notified,
    NotifyTakersIn,
    Overview,
    ReasonIn,
    ReportPatch,
    SuspendIn,
    Trace,
)
from app.schemas.catalog import ListingOut, OwnerCard
from app.schemas.common import NO_NUL
from app.services import admin, reports, trace
from app.services.audit import audit

router = APIRouter(prefix="/admin", tags=["admin"])

Query2 = Annotated[str, Query(min_length=2, max_length=100, pattern=NO_NUL)]
AccountStatus = Literal["active", "suspended"]


def _suspended(status: AccountStatus | None) -> bool | None:
    return None if status is None else status == "suspended"


@router.get("/overview", response_model=Overview)
def get_overview(_: Admin, db: Db) -> Any:
    return admin.overview(db)


@router.get("/search", response_model=Hits)
def get_search(who: Admin, db: Db, q: Query2) -> Any:
    return admin.search(db, who, q)


@router.get("/trace", response_model=Trace | Page[CustodyEventOut])
def get_trace(
    who: Admin,
    db: Db,
    claim_id: uuid.UUID | None = None,
    listing_id: uuid.UUID | None = None,
    user_id: uuid.UUID | None = None,
    provider_id: uuid.UUID | None = None,
    since: Annotated[TsIn | None, Query(alias="from")] = None,
    before: Annotated[TsIn | None, Query(alias="to")] = None,
    limit: Limit = 20,
    cursor: Cursor = None,
) -> Any:
    targets = {
        "claim": claim_id,
        "listing": listing_id,
        "user": user_id,
        "provider": provider_id,
    }
    chosen = [(kind, target) for kind, target in targets.items() if target]
    if len(chosen) != 1:
        raise AppError("BAD_REQUEST", "Give one of claim_id, listing_id, user_id, provider_id")
    kind, target = chosen[0]
    result: dict[str, Any]
    if claim_id:
        result = trace.of_claim(db, claim_id)
    elif listing_id:
        result = trace.of_listing(db, listing_id)
    else:
        result = trace.of_party(
            db,
            user_id=user_id,
            provider_id=provider_id,
            since=since,
            before=before,
            limit=limit,
            cursor=cursor,
        )
    audit(db, who, "trace_read", kind, target)
    db.commit()
    return result


# --- Reports ------------------------------------------------------------------
@router.get("/reports", response_model=Page[AdminReport])
def get_reports(
    _: Admin,
    db: Db,
    status: ReportStatus | None = None,
    kind: ReportKind | None = None,
    limit: Limit = 20,
    cursor: Cursor = None,
) -> Any:
    return reports.search(db, status, kind, limit, cursor)


@router.patch("/reports/{report_id}", response_model=AdminReport)
def patch_report(report_id: uuid.UUID, data: ReportPatch, who: Admin, db: Db) -> Any:
    return admin.settle_report(db, who, report_id, data.status, data.admin_note)


# --- Listings -----------------------------------------------------------------
@router.get("/listings", response_model=Page[OwnerCard])
def get_listings(
    _: Admin,
    db: Db,
    q: Query2 | None = None,
    governorate: GovernorateCode | None = None,
    status: ListingStatus | None = None,
    limit: Limit = 20,
    cursor: Cursor = None,
) -> Any:
    return admin.find_listings(db, q, governorate, status, limit, cursor)


@router.post("/listings/{listing_id}/notify-takers", response_model=Notified)
def notify_takers(listing_id: uuid.UUID, data: NotifyTakersIn, who: Admin, db: Db) -> Any:
    return {"notified": admin.notify_takers(db, who, listing_id, data)}


@router.post("/listings/{listing_id}/{action}", response_model=ListingOut)
def moderate_listing(
    listing_id: uuid.UUID,
    action: Literal["freeze", "unfreeze", "hide", "unhide"],
    data: ReasonIn,
    who: Admin,
    db: Db,
) -> Any:
    return admin.moderate(db, who, listing_id, action, data.reason)


# --- People and businesses ----------------------------------------------------
@router.get("/providers", response_model=Page[AdminProvider])
def get_providers(
    who: Admin,
    db: Db,
    q: Query2 | None = None,
    governorate: GovernorateCode | None = None,
    status: AccountStatus | None = None,
    limit: Limit = 20,
    cursor: Cursor = None,
) -> Any:
    return admin.find_providers(db, who, q, governorate, _suspended(status), limit, cursor)


@router.get("/providers/{provider_id}", response_model=AdminProvider)
def get_provider(provider_id: uuid.UUID, who: Admin, db: Db) -> Any:
    return admin.provider_detail(db, who, provider_id)


@router.post("/providers/{provider_id}/suspend", response_model=AdminProvider)
def suspend_provider(provider_id: uuid.UUID, data: SuspendIn, who: Admin, db: Db) -> Any:
    return admin.suspend_provider(db, who, provider_id, data.on, data.reason)


@router.get("/users", response_model=Page[AdminUser])
def get_users(
    who: Admin,
    db: Db,
    q: Query2 | None = None,
    governorate: GovernorateCode | None = None,
    status: AccountStatus | None = None,
    limit: Limit = 20,
    cursor: Cursor = None,
) -> Any:
    return admin.find_users(db, who, q, governorate, _suspended(status), limit, cursor)


@router.get("/users/{user_id}", response_model=AdminUserDetail)
def get_user(user_id: uuid.UUID, who: Admin, db: Db) -> Any:
    return admin.user_detail(db, who, user_id)


@router.post("/users/{user_id}/suspend", response_model=AdminUser)
def suspend_user(user_id: uuid.UUID, data: SuspendIn, who: Admin, db: Db) -> Any:
    return admin.suspend_user(db, who, user_id, data.on, data.reason)


# --- Machinery ----------------------------------------------------------------
@router.get("/jobs", response_model=list[JobOut])
def get_jobs(_: Admin, db: Db, state: Literal["dead", "due"] = "dead") -> Any:
    return [
        {
            "id": job.id,
            "kind": job.kind,
            "run_at": job.run_at,
            "attempts": job.attempts,
            "last_error": job.last_error,
        }
        for job in admin.jobs(db, state)
    ]


@router.post("/jobs/{job_id}/retry", status_code=http.HTTP_204_NO_CONTENT)
def retry_job(job_id: int, who: Admin, db: Db) -> None:
    admin.retry_job(db, who, job_id)


@router.get("/audit", response_model=Page[AuditOut])
def get_audit(_: Admin, db: Db, limit: Limit = 20, cursor: Cursor = None) -> Any:
    return admin.audit_log(db, limit, cursor)
