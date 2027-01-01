"""Section 28: the live line. One for each open page or app, for hints only."""

from __future__ import annotations

import json
import time
import uuid
from collections import deque
from contextlib import suppress
from typing import Any

import anyio
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app import live
from app.api.deps import who
from app.core.client_ip import limiter_identity
from app.core.errors import AppError
from app.core.rate_limit import live_limit
from app.live import online
from app.live.hub import FULL, SIGN_IN, TOO_MUCH, Hub, Line, with_db
from app.services import messages

router = APIRouter(tags=["messages"])

_HELLO_S = 10
_SILENCE_S = 90  # pages say "ping" every 25 seconds
_LONGEST = 4_096
_BUDGET = (30, 10.0)  # words in so many seconds
_TYPING_S = 1.5


class _CutError(Exception):
    def __init__(self, code: int) -> None:
        self.code = code


@router.websocket("/live")
async def line(socket: WebSocket) -> None:
    await socket.accept()
    hub = live.current()
    if hub is None or hub.is_full:
        await socket.close(FULL)
        return
    hub.held += 1
    try:
        await _talk(socket, hub)
    except _CutError as cut:
        await _close(socket, cut.code)
    except (TimeoutError, AppError):
        await _close(socket, FULL)
    except WebSocketDisconnect:
        pass  # the page was closed
    finally:
        hub.held -= 1


async def _close(socket: WebSocket, code: int) -> None:
    with suppress(RuntimeError, WebSocketDisconnect):  # the other end was quicker
        await socket.close(code)


async def _hear(socket: WebSocket, seconds: float) -> dict[str, Any]:
    with anyio.fail_after(seconds):
        text = await socket.receive_text()
    if len(text) > _LONGEST:
        raise _CutError(TOO_MUCH)
    try:
        said = json.loads(text)
    except ValueError:
        said = None
    if not isinstance(said, dict):
        raise _CutError(TOO_MUCH)
    return said


async def _talk(socket: WebSocket, hub: Hub) -> None:
    # The token comes in the first word, not in the address, which servers write down.
    live_limit(limiter_identity(socket))
    hello = await _hear(socket, _HELLO_S)
    try:
        person, session = await with_db(who, str(hello.get("token", "")))
    except AppError as refused:
        if refused.code == "SERVICE_UNAVAILABLE":
            raise
        raise _CutError(SIGN_IN) from None
    held = Line(user_id=str(person), session_id=session)
    hub.join(held)
    held.say(type="ready")
    try:
        # Whichever ends first ends the other one.
        async with anyio.create_task_group() as both:
            both.start_soon(_speak, socket, held)
            both.start_soon(_listen, socket, hub, held)
    except* (WebSocketDisconnect, TimeoutError, _CutError, RuntimeError, AppError) as group:
        cuts = [e for e in group.exceptions if isinstance(e, _CutError)]
        gone = any(isinstance(e, WebSocketDisconnect) for e in group.exceptions)
        raise cuts[0] if cuts else WebSocketDisconnect() if gone else _CutError(FULL) from None
    finally:
        hub.leave(held)


async def _speak(socket: WebSocket, held: Line) -> None:
    while True:
        text = await held.out.get()
        if isinstance(text, int):
            raise _CutError(text)
        await socket.send_text(text)


async def _listen(socket: WebSocket, hub: Hub, held: Line) -> None:
    words: deque[float] = deque(maxlen=_BUDGET[0])
    typed = 0.0
    while True:
        said = await _hear(socket, _SILENCE_S)
        now = time.monotonic()
        if len(words) == words.maxlen and now - words[0] < _BUDGET[1]:
            raise _CutError(TOO_MUCH)
        words.append(now)
        match said.get("type"):
            case "ping":
                held.say(type="pong")
            case "open":
                await _open(hub, held, said.get("conversation_id"))
            case "leave":
                hub.out_of_room(held)
            case "typing" if held.room and held.room.shares and now - typed >= _TYPING_S:
                typed = now
                live.typing(held.room.id, by_giver=held.room.giver)
            case _:
                pass  # a word of a newer page


async def _open(hub: Hub, held: Line, number: object) -> None:
    hub.out_of_room(held)
    try:
        room = await with_db(messages.room, uuid.UUID(str(number)), uuid.UUID(held.user_id))
    except (AppError, ValueError) as refused:
        if isinstance(refused, AppError) and refused.code == "SERVICE_UNAVAILABLE":
            raise
        return held.say(type="refused", conversation_id=number)
    # First listen, then look: whoever comes in between is not missed.
    hub.into_room(held, room)
    if room.shares and room.seen:
        held.here |= await with_db(online.among, room.others)
    held.say(type="open", conversation_id=room.id, online=bool(held.here))
