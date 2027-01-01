"""The things worth telling, as the services say them. Each call follows a commit."""

from __future__ import annotations

import time
import uuid
from collections.abc import Iterable
from datetime import datetime
from typing import Any

from app.core.types import ts
from app.live import hub
from app.models import Conversation, Message

Id = uuid.UUID | str
_PEOPLE = 50  # in one event, because the database limits its length


def message(
    said: Message,
    talk: Conversation,
    people: Iterable[uuid.UUID],
    *,
    title: str,
    name: str,
    shop: str | None,
) -> None:
    """``name`` is who wrote it; the receiver of an offer sees ``shop`` instead."""
    hub.tell(
        {
            "t": "message",
            "c": str(talk.id),
            "to": [str(person) for person in people],
            "receiver": str(talk.receiver_id),
            "sender": str(said.sender_id),
            "shop": shop if said.from_giver else None,
            "name": name,
            "title": title,
            "id": str(said.id),
            "client_id": str(said.client_id),
            "content": said.content,
            "at": ts(said.created_at),
        }
    )


def read(talk_id: Id, up_to: Id, *, by_giver: bool) -> None:
    hub.tell({"t": "read", "c": str(talk_id), "giver": by_giver, "id": str(up_to)})


def typing(talk_id: Id, *, by_giver: bool) -> None:
    hub.tell({"t": "typing", "c": str(talk_id), "giver": by_giver, "s": int(time.time())})


def notice(people: list[str], kind: str, data: dict[str, Any], at: datetime) -> None:
    """Something for their inbox. What it says goes along, so that an open page shows it
    without asking: a shop may have thousands of followers."""
    for start in range(0, len(people), _PEOPLE):
        who = people[start : start + _PEOPLE]
        hub.tell({"t": "notice", "who": who, "type": kind, "data": data, "at": ts(at)})


def again(people: Iterable[Id]) -> None:
    """Whoever talks with them right now looks at the conversation anew."""
    hub.tell({"t": "again", "who": [str(person) for person in people]})
