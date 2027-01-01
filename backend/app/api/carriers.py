"""Section 31: shipping companies, for everybody and for administrators."""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, status

from app.api.deps import Admin, Caller, Db
from app.schemas.shipping import AdminCarrier, AdminCarriers, CarrierIn, CarrierPatch, Carriers
from app.services import carriers

router = APIRouter(tags=["shipping"])


@router.get("/carriers", response_model=Carriers)
def get_carriers(user: Caller, db: Db) -> Any:
    return carriers.choices(db, user)


@router.get("/admin/carriers", response_model=AdminCarriers)
def get_all(_: Admin, db: Db) -> Any:
    return carriers.everything(db)


@router.post("/admin/carriers", status_code=status.HTTP_201_CREATED, response_model=AdminCarrier)
def post_carrier(data: CarrierIn, who: Admin, db: Db) -> Any:
    return carriers.add(db, who, data)


@router.patch("/admin/carriers/{carrier_id}", response_model=AdminCarrier)
def patch_carrier(carrier_id: uuid.UUID, data: CarrierPatch, who: Admin, db: Db) -> Any:
    return carriers.edit(db, who, carrier_id, data)
