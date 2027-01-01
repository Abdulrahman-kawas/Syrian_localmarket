"""Section 27: invoices, and who took which one out."""

from __future__ import annotations

import uuid
from typing import Annotated, Any, Literal

import anyio
from fastapi import APIRouter, Path, Query, Request, Response
from starlette.concurrency import run_in_threadpool

from app.api.deps import Admin, Caller, Db
from app.core.pages import Cursor, Limit, Page
from app.core.rate_limit import network, spend
from app.db.session import leave
from app.invoice.sheet import draw
from app.reference import Locale
from app.schemas.invoices import InvoiceCheck, InvoiceOut
from app.services import invoices

router = APIRouter(tags=["invoices"])

# Drawing a sheet keeps a CPU busy for a tenth of a second.
_drawing = anyio.CapacityLimiter(1)


@router.get("/invoices", response_model=Page[InvoiceOut])
def get_all(
    user: Caller,
    db: Db,
    side: Literal["buyer", "seller"] = "buyer",
    provider_id: uuid.UUID | None = None,
    limit: Limit = 20,
    cursor: Cursor = None,
) -> Any:
    return invoices.search(db, user, side, provider_id, limit, cursor)


@router.get("/invoices/{invoice_id}", response_model=InvoiceOut)
def get_one(invoice_id: uuid.UUID, user: Caller, db: Db) -> Any:
    return invoices.view(db, invoice_id, user)


@router.post(
    "/invoices/{invoice_id}/pdf",
    response_class=Response,
    responses={200: {"content": {"application/pdf": {"schema": {"type": "string"}}}}},
)
async def take_out(
    invoice_id: uuid.UUID, user: Caller, request: Request, db: Db, lang: Locale = "ar"
) -> Response:
    """A POST, because every time it is written down who took it out and when."""
    await run_in_threadpool(spend, "invoice", user.id)
    content, paper = await run_in_threadpool(
        invoices.pull, db, invoice_id, user, lang, request.url.netloc
    )
    leave(db)
    pdf = await anyio.to_thread.run_sync(draw, content, paper, lang, limiter=_drawing)
    return Response(
        pdf,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="lamma-{paper.document}-{paper.number}'
            f'-{lang}.pdf"',
            "Cache-Control": "no-store",
        },
    )


@router.get("/public/invoices/{code}", response_model=InvoiceCheck)
def check(code: Annotated[str, Path(max_length=40)], request: Request, db: Db) -> Any:
    spend("invoice_check", network(request))
    return invoices.check(db, code)


@router.get("/admin/invoices", response_model=Page[InvoiceOut])
def for_admin(
    who: Admin,
    db: Db,
    q: Annotated[str, Query(max_length=80)] = "",
    limit: Limit = 20,
    cursor: Cursor = None,
) -> Any:
    return invoices.for_admin(db, who, q, limit, cursor)
