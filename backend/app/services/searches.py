"""What people look for and do not find (contract 14.5), without who looked.

Counted in memory and written every half minute, so that no search waits for it. A server
that dies loses at most that half minute.
"""

from __future__ import annotations

import threading
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core import clock
from app.core.arabic import phrase
from app.core.logging import get_logger
from app.core.text import has_long_number
from app.db.session import SessionLocal
from app.models import SearchFact

logger = get_logger("app.searches")

EVERY_SECONDS = 30.0
# Different searches kept between two writes. More than that is somebody playing.
MOST = 5_000
_LENGTH = 80

_Key = tuple[date, str, str]  # day, governorate or "", words
_counts: dict[_Key, list[int]] = {}
_lock = threading.Lock()


def note(q: str, governorate: str | None, *, found: bool) -> None:
    """One search. Anything that could hold a phone number is not kept at all."""
    words = phrase(q)[:_LENGTH].strip()
    if not words or has_long_number(q):
        return
    key = (clock.local_date(clock.utcnow()), governorate or "", words)
    with _lock:
        if key not in _counts and len(_counts) >= MOST:
            return
        count = _counts.setdefault(key, [0, 0])
        count[0] += 1
        count[1] += not found


def write(db: Session) -> int:
    with _lock:
        counts = dict(_counts)
        _counts.clear()
    if not counts:
        return 0
    rows = [
        {"day": day, "governorate": place or None, "words": words, "asked": n, "unmet": unmet}
        # Always in the same order, so that two servers never wait for each other.
        for (day, place, words), (n, unmet) in sorted(counts.items())
    ]
    statement = insert(SearchFact)
    db.execute(
        statement.on_conflict_do_update(
            index_elements=[SearchFact.day, SearchFact.governorate, SearchFact.words],
            set_={
                "asked": SearchFact.asked + statement.excluded.asked,
                "unmet": SearchFact.unmet + statement.excluded.unmet,
            },
        ),
        rows,
    )
    db.commit()
    return len(rows)


def _write_or_log() -> None:
    try:
        with SessionLocal() as db:
            write(db)
    except Exception as exc:  # noqa: BLE001 - statistics never stop a server
        logger.error("searches_not_written", exc_info=exc)


@contextmanager
def writing() -> Iterator[None]:
    """Write every half minute, and once more at the end."""
    stopping = threading.Event()

    def run() -> None:
        while not stopping.wait(EVERY_SECONDS):
            _write_or_log()

    thread = threading.Thread(target=run, name="searches", daemon=True)
    thread.start()
    try:
        yield
    finally:
        stopping.set()
        thread.join()
        _write_or_log()
