"""Section 25: somebody else keeps it and hands it over. Whoever has the link is them."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Path, Response

from app.api.deps import Db
from app.core.rate_limit import spend
from app.schemas.keeper import KeeperHandover, KeeperPage
from app.services import keeper

router = APIRouter(prefix="/keeper", tags=["keeper"])

Link = Annotated[str, Path(max_length=80)]


@router.get("/{link}", response_model=KeeperPage)
def get_page(link: Link, db: Db, response: Response) -> Any:
    response.headers["Cache-Control"] = "no-store"
    return keeper.page(db, link)


@router.post("/{link}/handover", response_model=KeeperPage)
def hand_over(link: Link, data: KeeperHandover, db: Db) -> Any:
    spend("handover", data.claim_id)
    return keeper.hand_over(db, link, data)
