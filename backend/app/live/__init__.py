"""Messages that arrive at once (docs/CONTRACT.md, section 28).

Every open page keeps one line to one of the servers. The servers tell each other what
happened through the database they share anyway (``bus``), and each one passes it on to
the pages it holds (``hub``). What goes over a line is only a hint that is quicker than
asking: messages are sent, kept and read over the ordinary routes, and whoever has no line
asks every few seconds as before. So nothing is ever lost with a line.
"""

from __future__ import annotations

from app.live.hub import Hub, Room, current, from_afar, running
from app.live.signals import again, message, notice, read, typing

__all__ = [
    "Hub",
    "Room",
    "again",
    "current",
    "from_afar",
    "message",
    "notice",
    "read",
    "running",
    "typing",
]
