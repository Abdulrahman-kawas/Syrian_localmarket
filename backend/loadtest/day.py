"""How many people can use it at the same time? An evening with everything going on at once.

    python -m loadtest.day --url http://127.0.0.1:8941 --people 250,500,1000 --seconds 40

Several copies of the server: --url with their addresses, separated by commas.

Each person has the site open and does what people do, with the pauses people make: most look
around, some write with a shop (the page asks for answers every six seconds), some stand in
front of it with the number on their screen (every four seconds), and some reserve or cancel.
The steps grow until answers get slow or fail. Start the server as for ``loadtest.run``.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import random
import time
import uuid
from collections import Counter, defaultdict, deque
from typing import Any
from urllib.parse import urlencode, urlsplit

from app.geo.places import Place
from app.reference import CATEGORIES
from loadtest.run import API, WORDS
from loadtest.seed import _near, _towns

LOOKS, WRITES, SHOWS = "looks around", "writes", "shows the number"
# Of a hundred people online; and how long each of them waits before the next step.
SHARES = {LOOKS: 70, WRITES: 18, SHOWS: 12}
PAUSE_S = {LOOKS: 7.0, WRITES: 6.0, SHOWS: 4.0}
SLOW_S = 15.0  # a person gives up
WARM_UP_S = 10


class Wire:
    """Open connections, shared and dealt out in turn, as a proxy in front of several copies
    of the server does."""

    def __init__(self, bases: str) -> None:
        places = [urlsplit(base) for base in bases.split(",")]
        self._servers = [(at.hostname or "127.0.0.1", at.port or 80) for at in places]
        self._idle: list[deque[tuple[asyncio.StreamReader, asyncio.StreamWriter]]]
        self._idle = [deque() for _ in self._servers]
        self._turn = 0

    async def ask(
        self, method: str, path: str, token: str | None, body: Any = None, once: bool = False
    ) -> tuple[int, Any]:
        raw = b"" if body is None else json.dumps(body).encode()
        head = [f"{method} {API}{path} HTTP/1.1", "Host: 127.0.0.1"]
        head += [f"Content-Length: {len(raw)}", "Content-Type: application/json"]
        if token:
            head.append(f"Authorization: Bearer {token}")
        if once:
            head.append(f"Idempotency-Key: {uuid.uuid4()}")
        self._turn = server = (self._turn + 1) % len(self._servers)
        reader, writer = await self._open(server)
        try:
            writer.write("\r\n".join(head).encode() + b"\r\n\r\n" + raw)
            await writer.drain()
            lines = (await reader.readuntil(b"\r\n\r\n")).decode("latin-1").split("\r\n")
            named = dict(line.lower().split(": ", 1) for line in lines[1:] if ": " in line)
            text = await reader.readexactly(int(named.get("content-length", 0)))
        except BaseException:
            writer.close()
            raise
        if named.get("connection") == "close":
            writer.close()
        else:
            self._idle[server].append((reader, writer))
        return int(lines[0].split()[1]), json.loads(text) if text else None

    async def _open(self, server: int) -> tuple[asyncio.StreamReader, asyncio.StreamWriter]:
        while self._idle[server]:
            reader, writer = self._idle[server].popleft()
            if not reader.at_eof() and not writer.is_closing():
                return reader, writer
            writer.close()
        return await asyncio.open_connection(*self._servers[server])


class Person:
    def __init__(self, wire: Wire, seed: int, does: str, log: Log) -> None:
        self.wire, self.does, self.log = wire, does, log
        self.rng = random.Random(seed)  # noqa: S311 - repeatable traffic
        self.home: Place = _towns(self.rng, 1)[0]
        self.token = ""
        self.claim: str | None = None
        self.room: str | None = None

    async def sign_in(self, seed: int) -> None:
        who = {"email": f"day.{seed}.{time.time_ns()}@example.com", "locale": "ar"}
        _, sent = await self.wire.ask("POST", "/auth/email/start", None, who)
        answer = {**who, "code": sent["dev_code"], "first_name": "زائر", "last_name": "تجربة"}
        _, session = await self.wire.ask("POST", "/auth/email/verify", None, answer)
        self.token = session["access_token"]

    async def ask(
        self, kind: str, method: str, path: str, body: Any = None, once: bool = False
    ) -> Any:
        began = time.perf_counter()
        try:
            async with asyncio.timeout(SLOW_S):
                status, answer = await self.wire.ask(method, path, self.token, body, once)
        except (OSError, TimeoutError, asyncio.IncompleteReadError) as error:
            status, answer = 0, {"error": {"code": type(error).__name__}}
        self.log.add(kind, time.perf_counter() - began, status, answer)
        return answer if 200 <= status < 300 else None

    async def shops(self, **more: Any) -> list[dict[str, Any]]:
        lat, lng, _ = _near(self.rng, self.home)
        query = {"lat": round(lat, 5), "lng": round(lng, 5), "limit": 20, **more}
        page = await self.ask("list", "GET", f"/listings?{urlencode(query)}")
        return page["items"] if page else []

    async def look(self) -> None:
        dice = self.rng.random()
        if dice < 0.25:
            await self.ask("who am I", "GET", "/users/me")
        elif dice < 0.4:
            lat, lng, _ = _near(self.rng, self.home)
            width = 360 / 2 ** self.rng.choice((11, 12, 13, 14, 15)) * 1.5
            box = (lng - width / 2, lat - width * 0.8, lng + width / 2, lat + width * 0.8)
            query = {"bbox": ",".join(f"{v:.5f}" for v in box), "zoom": 14}
            await self.ask("map", "GET", f"/map?{urlencode(query)}")
        else:
            more = self.rng.choice(
                ({}, {}, {}, {"offer_type": "sale"}, {"sort": "discount"})
                + ({"q": self.rng.choice(WORDS)}, {"category": self.rng.choice(CATEGORIES).slug})
            )
            found = await self.shops(**more)
            if found and self.rng.random() < 0.5:
                await self.ask("one offer", "GET", f"/listings/{self.rng.choice(found)['id']}")

    async def write(self) -> None:
        if self.room is None:
            sale = await self.shops(offer_type="sale")
            if sale:
                body = {"listing_id": self.rng.choice(sale)["id"]}
                room = await self.ask("open a chat", "POST", "/conversations", body)
                self.room = room["id"] if room else None
            return
        if self.rng.random() < 0.25:
            body = {"client_id": str(uuid.uuid4()), "content": "مرحبا، لإيمتى المحل فاتح؟"}
            await self.ask("write", "POST", f"/conversations/{self.room}/messages", body)
        await self.ask("read a chat", "GET", f"/conversations/{self.room}/messages")

    async def show(self) -> None:
        if self.claim is None:
            sale = await self.shops(offer_type="sale")
            if sale:
                body = {"listing_id": self.rng.choice(sale)["id"], "quantity": 1}
                claim = await self.ask("reserve", "POST", "/claims", body, once=True)
                self.claim = claim["id"] if claim else None
            return
        if self.rng.random() < 0.08:
            await self.ask("cancel", "POST", f"/claims/{self.claim}/cancel", {})
            self.claim = None
            return
        step = {"showing_step": int(time.time() // 60)}
        await self.ask("the number", "POST", f"/claims/{self.claim}/presence", step)

    async def live(self, end: float) -> None:
        step = {LOOKS: self.look, WRITES: self.write, SHOWS: self.show}[self.does]
        await asyncio.sleep(self.rng.random() * PAUSE_S[self.does])
        while time.time() < end:
            await step()
            await asyncio.sleep(PAUSE_S[self.does] * self.rng.uniform(0.6, 1.4))


class Log:
    def __init__(self) -> None:
        self.times: dict[str, list[float]] = defaultdict(list)
        self.bad: Counter[str] = Counter()
        self.no: Counter[str] = Counter()

    def add(self, kind: str, took: float, status: int, answer: Any) -> None:
        self.times[kind].append(took)
        code = f"{status} {answer['error']['code']}" if status == 0 or status >= 400 else ""
        if status == 0 or status >= 500 or status == 429:
            self.bad[f"{kind}: {code}"] += 1
        elif code:  # a polite no, such as "somebody was faster"
            self.no[f"{kind}: {code}"] += 1


def _line(name: str, times: list[float]) -> str:
    times = sorted(times)
    at = [times[min(len(times) - 1, int(len(times) * s))] * 1000 for s in (0.5, 0.95, 0.99)]
    return f"{name:<16}{len(times):>8}" + "".join(f"{value:>9.0f}" for value in at)


async def _day(base: str, steps: list[int], seconds: float, details: bool) -> None:
    wire, people = Wire(base), list[Person]()
    does = [kind for kind, share in SHARES.items() for _ in range(share)]
    random.Random(1).shuffle(does)  # noqa: S311
    gate = asyncio.Semaphore(16)

    async def join(number: int) -> None:
        async with gate:
            person = Person(wire, number, does[number % 100], Log())
            await person.sign_in(number)
            people.append(person)

    print(f"{'online':>7}{'req/s':>8}{'p50 ms':>9}{'p95 ms':>9}{'p99 ms':>9}{'failed':>9}")
    for count in steps:
        await asyncio.gather(*(join(number) for number in range(len(people), count)))
        log, warm_up = Log(), Log()
        for person in people:
            person.log = warm_up  # everybody opens the page at once: that is no evening
        end = time.time() + WARM_UP_S + seconds
        living = asyncio.gather(*(person.live(end) for person in people))
        await asyncio.sleep(WARM_UP_S)
        for person in people:
            person.log = log
        await living
        log.bad += warm_up.bad
        everything = sorted(took for times in log.times.values() for took in times)
        at = [everything[int(len(everything) * s)] * 1000 for s in (0.5, 0.95, 0.99)]
        failed = sum(log.bad.values())
        print(
            f"{count:>7}{len(everything) / seconds:>8.0f}"
            + "".join(f"{value:>9.0f}" for value in at)
            + f"{failed / len(everything):>9.2%}",
            flush=True,
        )
        if details:
            for kind in sorted(log.times):
                print("   ", _line(kind, log.times[kind]))
        for name, many in (log.bad + log.no).most_common(6):
            print(f"    {many:>6} × {name}", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8941")
    parser.add_argument("--people", default="250,500,1000")
    parser.add_argument("--seconds", type=float, default=40)
    parser.add_argument("--details", action="store_true")
    chosen = parser.parse_args()
    steps = [int(step) for step in chosen.people.split(",")]
    asyncio.run(_day(chosen.url, steps, chosen.seconds, chosen.details))


if __name__ == "__main__":
    main()
