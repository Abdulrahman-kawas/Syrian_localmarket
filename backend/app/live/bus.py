"""What the servers tell each other: LISTEN and NOTIFY of the database, in one thread and on
one connection for each server.

The thread sends everything that waits in one short transaction of its own. Doing it in the
transaction of the message would make all messages of the country wait for each other: the
database gives notices out one transaction after the other, disk included.
"""

from __future__ import annotations

import json
import selectors
import socket
import threading
from collections import deque
from collections.abc import Callable
from contextlib import closing, suppress
from typing import Any

import psycopg2  # type: ignore[import-untyped]
from sqlalchemy.engine import make_url

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger("app.live")

CHANNEL = "lamma_live"
Event = dict[str, Any]

_LONGEST = 7_900  # bytes; the database refuses 8,000
_MOST = 10_000  # events kept while the database is away
_AT_ONCE = 200
_QUIET_S = 20.0  # after that long without a word: is the connection still there?
_WAIT_S = (0.5, 15.0)
_TELL = "SELECT count(pg_notify(%s, event)) FROM unnest(%s::text[]) AS event"


def _address() -> str:
    """Straight to the database: a pooler in transaction mode cannot pass notices on."""
    url = make_url(settings.migration_database_url or settings.database_url)
    return url.set(drivername="postgresql").render_as_string(hide_password=False)


class Bus:
    def __init__(
        self,
        heard: Callable[[Event], None] | None = None,
        missed: Callable[[], None] = lambda: None,
    ) -> None:
        """``heard`` and ``missed`` are called in the thread of the bus. ``missed``: for a
        while nobody listened, so something may have happened. Without ``heard`` it only
        tells."""
        self._heard = heard
        self._missed = missed
        self._waiting: deque[str] = deque(maxlen=_MOST)
        self._bell, self._button = socket.socketpair()
        self._bell.setblocking(False)
        self._button.setblocking(False)
        self._over = threading.Event()
        self.ready = threading.Event()
        self._thread = threading.Thread(target=self._run, name="live-bus", daemon=True)

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._over.set()
        self._ring()
        self._thread.join(timeout=5)
        self._bell.close()
        self._button.close()

    def tell(self, event: Event) -> bool:
        """From any thread, without waiting. False: too long to be told."""
        text = json.dumps(event, ensure_ascii=False, separators=(",", ":"))
        if len(text.encode()) > _LONGEST:
            return False
        self._waiting.append(text)
        self._ring()
        return True

    def _ring(self) -> None:
        with suppress(OSError):  # full: it rings already; closed: nobody listens any more
            self._button.send(b"!")

    def _run(self) -> None:
        wait, gap = _WAIT_S[0], False
        while not self._over.is_set():
            try:
                with closing(psycopg2.connect(_address(), connect_timeout=5)) as line:
                    line.autocommit = True
                    if self._heard:
                        with line.cursor() as cursor:
                            cursor.execute(f"LISTEN {CHANNEL}")
                    if gap:
                        self._missed()
                    self.ready.set()
                    wait = _WAIT_S[0]
                    self._serve(line)
            except (psycopg2.Error, OSError) as exc:
                logger.error("live_bus_lost", exc_info=exc)
                gap = True
                self._over.wait(wait)
                wait = min(wait * 2, _WAIT_S[1])

    def _serve(self, line: Any) -> None:
        # Not select(): that one cannot count beyond 1,024, and a server holds more lines.
        with selectors.DefaultSelector() as doors, line.cursor() as cursor:
            doors.register(line, selectors.EVENT_READ)
            doors.register(self._bell, selectors.EVENT_READ)
            while not self._over.is_set():
                if not doors.select(_QUIET_S):
                    cursor.execute("SELECT 1")
                self._quiet_bell()
                while self._waiting:
                    self._pass_on(cursor)
                line.poll()
                while line.notifies:
                    self._hear(line.notifies.pop(0).payload)

    def _quiet_bell(self) -> None:
        with suppress(BlockingIOError):
            while self._bell.recv(4096):
                pass

    def _pass_on(self, cursor: Any) -> None:
        batch = [self._waiting.popleft() for _ in range(min(_AT_ONCE, len(self._waiting)))]
        try:
            cursor.execute(_TELL, (CHANNEL, batch))
        except psycopg2.Error:
            self._waiting.extendleft(reversed(batch))  # once more on the next connection
            raise

    def _hear(self, text: str) -> None:
        try:
            if self._heard:
                self._heard(json.loads(text))
        except Exception as exc:  # noqa: BLE001 - one bad event must not stop all others
            logger.error("live_event_failed", exc_info=exc)
