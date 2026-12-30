"""Syrian calendar days, and identifiers in order of time."""

from __future__ import annotations

import time
import uuid
from datetime import UTC, date, datetime

import pytest

from app.core import clock
from app.core.ids import uuid7


@pytest.mark.parametrize(
    ("utc", "day"),
    [
        # Syria is three hours ahead all year, since 2022.
        ((2026, 7, 1, 20, 59), date(2026, 7, 1)),
        ((2026, 7, 1, 21, 0), date(2026, 7, 2)),
        ((2026, 12, 31, 20, 59), date(2026, 12, 31)),
        ((2026, 12, 31, 21, 0), date(2027, 1, 1)),
    ],
)
def test_a_day_begins_at_midnight_in_syria(utc: tuple[int, ...], day: date) -> None:
    year, month, monthday, hour, minute = utc
    assert clock.local_date(datetime(year, month, monthday, hour, minute, tzinfo=UTC)) == day


def test_a_day_ends_at_midnight_in_syria() -> None:
    assert clock.end_of_day(date(2026, 3, 10)) == datetime(2026, 3, 10, 21, 0, tzinfo=UTC)


def test_a_moment_without_a_time_zone_is_an_error() -> None:
    with pytest.raises(ValueError, match="naive"):
        clock.local_date(datetime(2026, 1, 1))  # noqa: DTZ001


def test_ids_are_valid_unique_and_in_order() -> None:
    ids = [uuid7() for _ in range(5_000)]
    assert len(set(ids)) == len(ids)
    assert {(i.version, i.variant) for i in ids} == {(7, uuid.RFC_4122)}
    early = uuid7()
    time.sleep(0.002)
    assert early < uuid7()
    millis = uuid7().int >> 80
    assert abs(millis - time.time() * 1000) < 1_000
