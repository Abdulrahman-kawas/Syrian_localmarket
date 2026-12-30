"""Section 14.5: what the market shows, without anybody in it."""

from __future__ import annotations

from datetime import date
from typing import Annotated, Any

from fastapi import APIRouter, Query, Response

from app.api.deps import Admin, Db
from app.reference import CategorySlug, ExportGroup, GovernorateCode
from app.schemas.market import Insights
from app.services import insights

router = APIRouter(prefix="/admin/insights", tags=["admin"])

Since = Annotated[date, Query(alias="from")]
Until = Annotated[date, Query(alias="to")]


@router.get("", response_model=Insights)
def get_insights(
    _: Admin,
    db: Db,
    since: Since,
    until: Until,
    governorate: GovernorateCode | None = None,
    category: CategorySlug | None = None,
) -> Any:
    return insights.overview(db, since, until, governorate, category)


@router.get(
    "/export",
    response_class=Response,
    responses={200: {"content": {"text/csv": {"schema": {"type": "string"}}}}},
)
def get_export(who: Admin, db: Db, since: Since, until: Until, group: ExportGroup) -> Response:
    """Closed months only, and nothing that fewer than five givers stand behind."""
    return Response(
        insights.export(db, who, since, until, group),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="market-{group}-{since}-{until}.csv"',
            "Cache-Control": "no-store",
        },
    )
