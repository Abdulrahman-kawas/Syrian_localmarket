"""The lines of one server, and what goes over them.

Everything here runs in the event loop, so nothing needs a lock. Only ``tell`` may be called
from any thread.
"""

from __future__ import annotations

import asyncio
import json
import time
import uuid
from collections.abc import AsyncIterator, Callable, Iterable, Iterator
from contextlib import asynccontextmanager, contextmanager
from dataclasses import dataclass, field
from typing import Any

from anyio import to_thread

from app.core.config import settings
from app.core.errors import AppError
from app.core.logging import get_logger
from app.db.session import get_db
from app.live import online
from app.live.bus import Bus, Event

logger = get_logger("app.live")

# Why a line is cut: the page signs in anew, or asks again a little later.
SIGN_IN = 4401
TOO_SLOW = 4408
TOO_MUCH = 4429
FULL = 1013

_TICK_S = 1.0
_ROUND_S = 30.0  # everybody here is written down anew, and every sign-in is looked at
_GRACE_S = 8.0  # a weak network drops a line and takes it up again: nobody left
_STALE_S = 5
_WAITING = 64  # answers that may wait for a slow phone
_CHUNK = 1_000

_open_db = asynccontextmanager(get_db)


async def with_db[T](work: Callable[..., T], *args: Any, **named: Any) -> T:
    """Ask the database in a thread, and only when there is room, as every request does."""
    async with _open_db() as db:
        return await to_thread.run_sync(lambda: work(db, *args, **named))


@dataclass(frozen=True)
class Room:
    """The conversation that a page shows, from its own side."""

    id: str
    giver: bool
    others: frozenset[str]
    shares: bool  # both may write, so each sees that the other types
    seen: bool  # and both have their chat open, so each sees that the other is here


@dataclass(eq=False)
class Line:
    user_id: str
    session_id: uuid.UUID
    out: asyncio.Queue[str | int] = field(default_factory=lambda: asyncio.Queue(_WAITING))
    room: Room | None = None
    here: set[str] = field(default_factory=set)  # who of the other side is
    cut: bool = False

    def say(self, **what: Any) -> None:
        self.pass_on(_text(what))

    def pass_on(self, text: str) -> None:
        if self.cut:
            return
        try:
            self.out.put_nowait(text)
        except asyncio.QueueFull:
            self.end(TOO_SLOW)

    def end(self, code: int) -> None:
        """Cut it. What was still waiting is asked for on the next line."""
        if self.cut:
            return
        self.cut = True
        while not self.out.empty():
            self.out.get_nowait()
        self.out.put_nowait(code)


def _text(what: dict[str, Any]) -> str:
    return json.dumps(what, ensure_ascii=False, separators=(",", ":"))


class Hub:
    def __init__(self) -> None:
        self.server = uuid.uuid4()
        self.held = 0  # lines, also those that have not said yet who they are
        self._loop = asyncio.get_running_loop()
        self._people: dict[str, set[Line]] = {}
        self._rooms: dict[str, set[Line]] = {}
        self._watched: dict[str, set[Line]] = {}  # somebody -> who wants to know if they are here
        self._came: set[str] = set()
        self._went: dict[str, float] = {}
        self._bus = Bus(self._from_bus, self._after_a_gap)
        self._hearing: dict[str, Callable[[Event], None]] = {
            "message": self._message,
            "read": self._read,
            "typing": self._typing,
            "online": self._online,
            "notice": self._notice,
            "again": self._again,
        }

    @property
    def is_full(self) -> bool:
        return self.held >= settings.live_connections

    # --- From the bus ---------------------------------------------------------
    def _from_bus(self, event: Event) -> None:
        self._loop.call_soon_threadsafe(self.hear, event)

    def _after_a_gap(self) -> None:
        self._loop.call_soon_threadsafe(self._everybody_again)

    def _everybody_again(self) -> None:
        for lines in self._people.values():
            _say(lines, {"type": "refresh"})

    def tell(self, event: Event) -> None:
        if not self._bus.tell(event) and event["t"] == "message":
            # Longer than the database passes on: they fetch it.
            self._bus.tell({"t": "message", "c": event["c"], "to": event["to"], "id": None})

    def hear(self, event: Event) -> None:
        self._hearing[event["t"]](event)

    def _message(self, event: Event) -> None:
        for person in event["to"]:
            lines = self._people.get(person)
            if not lines:
                continue
            if event["id"] is None:
                _say(lines, {"type": "refresh"})
                continue
            shop = event["shop"] if person == event["receiver"] else None
            said = {
                "id": event["id"],
                "client_id": event["client_id"],
                "mine": person == event["sender"],
                "sender_name": shop or event["name"],
                "content": event["content"],
                "created_at": event["at"],
            }
            _say(
                lines,
                {
                    "type": "message",
                    "conversation_id": event["c"],
                    "title": event["title"],
                    "message": said,
                },
            )

    def _notice(self, event: Event) -> None:
        what = {name: event[name] for name in ("type", "data")} | {"created_at": event["at"]}
        lines = set[Line]().union(*(self._people.get(person, ()) for person in event["who"]))
        _say(lines, {"type": "notice", "notice": what})

    def _across(self, event: Event) -> list[Line]:
        """Who has this conversation open on the other side."""
        lines = self._rooms.get(event["c"], ())
        return [line for line in lines if line.room and line.room.giver != event["giver"]]

    def _read(self, event: Event) -> None:
        what = {"type": "read", "conversation_id": event["c"], "read_to": event["id"]}
        _say(self._across(event), what)

    def _typing(self, event: Event) -> None:
        if time.time() - event["s"] <= _STALE_S:
            _say(self._across(event), {"type": "typing", "conversation_id": event["c"]})

    def _again(self, event: Event) -> None:
        lines = set[Line]().union(*(self._watched.get(person, ()) for person in event["who"]))
        _say(lines, {"type": "refresh"})

    def _online(self, event: Event) -> None:
        for person in event["who"]:
            for line in self._watched.get(person, ()):
                if not line.room or not (line.room.shares and line.room.seen):
                    continue
                before = bool(line.here)
                (line.here.add if event["on"] else line.here.discard)(person)
                if bool(line.here) != before:
                    line.say(type="online", conversation_id=line.room.id, online=not before)

    # --- Lines ----------------------------------------------------------------
    def join(self, line: Line) -> None:
        self._went.pop(line.user_id, None)
        if line.user_id not in self._people:
            self._people[line.user_id] = set()
            self._came.add(line.user_id)
        self._people[line.user_id].add(line)

    def leave(self, line: Line) -> None:
        self.out_of_room(line)
        if _without(self._people, line.user_id, line):
            self._went[line.user_id] = self._loop.time() + _GRACE_S

    def into_room(self, line: Line, room: Room) -> None:
        self.out_of_room(line)
        line.room = room
        self._rooms.setdefault(room.id, set()).add(line)
        for person in room.others:
            self._watched.setdefault(person, set()).add(line)

    def out_of_room(self, line: Line) -> None:
        room, line.room, line.here = line.room, None, set()
        if room is None:
            return
        _without(self._rooms, room.id, line)
        for person in room.others:
            _without(self._watched, person, line)

    # --- Once in a while ------------------------------------------------------
    async def _tend(self) -> None:
        last = self._loop.time()
        while True:
            await asyncio.sleep(_TICK_S)
            now = self._loop.time()
            whole = now - last >= _ROUND_S
            if whole:
                last = now
            try:
                await self._write_down(now, whole=whole)
                if whole:
                    await self._look_at_sign_ins()
            except AppError:
                pass  # the server is busy; the next second will do
            except Exception as exc:  # noqa: BLE001 - the lines stay; it is tried again
                logger.error("live_round_failed", exc_info=exc)

    async def _write_down(self, now: float, *, whole: bool) -> None:
        went = [person for person, until in self._went.items() if until <= now]
        fresh, self._came = self._came, set()
        came = [person for person in fresh if person in self._people]
        if not (came or went or whole):
            return
        try:
            gone = await with_db(online.write, self.server, came, went, all_=whole)
        except Exception:
            self._came |= fresh
            raise
        for person in went:
            # Somebody who came back meanwhile is not gone, and is written down anew.
            if self._went.pop(person, None) is None:
                self._came.add(person)
        for on, people in ((True, came), (False, [p for p in gone if p not in self._people])):
            for start in range(0, len(people), 100):
                self.tell({"t": "online", "on": on, "who": people[start : start + 100]})

    async def _look_at_sign_ins(self) -> None:
        lines = [line for group in self._people.values() for line in group]
        for start in range(0, len(lines), _CHUNK):
            chunk = lines[start : start + _CHUNK]
            good = await with_db(online.still_in, {line.session_id for line in chunk})
            for line in chunk:
                if line.session_id not in good:
                    line.end(SIGN_IN)

    @asynccontextmanager
    async def at_work(self) -> AsyncIterator[Hub]:
        self._bus.start()
        rounds = asyncio.create_task(self._tend())
        try:
            yield self
        finally:
            rounds.cancel()
            await to_thread.run_sync(self._bus.stop)
            try:
                await with_db(online.leave, self.server)
            except Exception as exc:  # noqa: BLE001 - they are forgotten in a minute anyway
                logger.warning("live_leave_failed", exc_info=exc)

    async def heard_the_bus(self, seconds: float) -> bool:
        """Whether events arrive yet. For tests."""
        return await to_thread.run_sync(self._bus.ready.wait, seconds)


def _say(lines: Iterable[Line], what: dict[str, Any]) -> None:
    text = None
    for line in lines:
        text = text or _text(what)
        line.pass_on(text)


def _without(groups: dict[str, set[Line]], key: str, line: Line) -> bool:
    """Take a line out of a group. True when nobody is left in it."""
    group = groups.get(key)
    if group is None:
        return False
    group.discard(line)
    if group:
        return False
    del groups[key]
    return True


# --- The one of this process --------------------------------------------------
_current: Hub | None = None
_afar: Bus | None = None


def _lines_are_possible() -> bool:
    return bool(settings.live_connections) and not (
        settings.db_pgbouncer and not settings.migration_database_url
    )


def current() -> Hub | None:
    return _current


@asynccontextmanager
async def running() -> AsyncIterator[None]:
    """While the server runs. With LIVE_CONNECTIONS=0, or behind a pooler without a direct
    address, there are no lines, and every page asks every few seconds."""
    global _current
    if not _lines_are_possible():
        yield
        return
    async with Hub().at_work() as hub:
        _current = hub
        try:
            yield
        finally:
            _current = None


@contextmanager
def from_afar() -> Iterator[None]:
    """For a process that only works in the background: it holds no lines, yet what happens
    there, such as a reservation that runs out, is told by the servers that do."""
    global _afar
    if not _lines_are_possible():
        yield
        return
    _afar = bus = Bus()
    bus.start()
    try:
        yield
    finally:
        _afar = None
        bus.stop()


def tell(event: Event) -> None:
    """From any thread, and without an effect where there are no lines."""
    if _current is not None:
        _current.tell(event)
    elif _afar is not None:
        _afar.tell(event)
