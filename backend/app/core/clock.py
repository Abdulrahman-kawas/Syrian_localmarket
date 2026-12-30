"""The only place that knows what "today" means.

Food dates are Syrian calendar dates. The server's own time zone must never decide
whether something has expired, so nothing else may call ``date.today()`` (enforced by
ruff's DTZ rules). ``syria_today()`` is the SQL twin (migration 0003).
"""

from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

LOCAL_TZ = ZoneInfo("Asia/Damascus")


def utcnow() -> datetime:
    """The present. Tests move this one function to travel in time, so call it as
    ``clock.utcnow()`` and never use the database's ``now()`` in a rule."""
    return datetime.now(UTC)


def local_date(moment: datetime) -> date:
    """Calendar date in Syria at the given aware moment."""
    if moment.tzinfo is None:
        raise ValueError("naive datetime")
    return moment.astimezone(LOCAL_TZ).date()


def today() -> date:
    return local_date(utcnow())


def start_of_day(day: date) -> datetime:
    """Midnight in Syria, as an aware UTC datetime."""
    return datetime.combine(day, time.min, tzinfo=LOCAL_TZ).astimezone(UTC)


def end_of_day(day: date) -> datetime:
    """The last moment of a Syrian calendar day, as an aware UTC datetime."""
    return start_of_day(day + timedelta(days=1))
