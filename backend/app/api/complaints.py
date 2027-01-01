"""Section 21: writing to the people behind the service, with or without an account."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from fastapi import APIRouter, Request, status
from pydantic import BaseModel

from app.api.deps import Db, MaybeCaller
from app.core.client_ip import limiter_identity
from app.core.rate_limit import spend
from app.schemas.common import Created, text
from app.services import reports

router = APIRouter(prefix="/complaints", tags=["complaints"])


class ComplaintIn(BaseModel):
    kind: Literal["complaint", "idea"]
    note: Annotated[str, text(3, 2000)]
    contact: Annotated[str, text(0, 120)] | None = None


@router.post("", status_code=status.HTTP_201_CREATED, response_model=Created)
def write_to_us(data: ComplaintIn, request: Request, user: MaybeCaller, db: Db) -> Any:
    # Members count for themselves: a whole town may share the address of its mobile network.
    if user:
        spend("complaint", user.id)
    else:
        spend("complaint_ip", limiter_identity(request))
    return reports.write(db, user, data.kind, data.note, data.contact)
