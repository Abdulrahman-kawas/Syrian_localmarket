"""Signs of life for load balancers and for people on call."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from fastapi import APIRouter, Response, status
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError

from app import __version__
from app.core import clock
from app.core.types import Ts
from app.db.session import SessionLocal
from app.models import Job, WorkerBeat

router = APIRouter(prefix="/health", tags=["health"])


class Ready(BaseModel):
    db: bool
    worker_last_seen: Ts | None
    jobs_dead: int
    oldest_due_job_s: int


@router.get("/live")
def live() -> dict[str, str]:
    return {"status": "ok", "version": __version__}


@router.get("/ready", response_model=Ready)
def ready(response: Response) -> Any:
    """200 when requests can be served. A silent worker is shown, but is no reason to
    take the API away from people."""
    try:
        with SessionLocal() as db:
            seen = db.scalar(select(func.max(WorkerBeat.seen_at)))
            dead = db.scalar(select(func.count()).where(Job.dead_at.is_not(None)))
            oldest: datetime | None = db.scalar(
                select(func.min(Job.run_at)).where(Job.dead_at.is_(None))
            )
    except SQLAlchemyError:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {"db": False, "worker_last_seen": None, "jobs_dead": 0, "oldest_due_job_s": 0}
    waiting = (clock.utcnow() - oldest).total_seconds() if oldest else 0
    return {
        "db": True,
        "worker_last_seen": seen,
        "jobs_dead": dead,
        "oldest_due_job_s": max(0, int(waiting)),
    }
