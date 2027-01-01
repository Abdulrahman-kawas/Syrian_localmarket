"""Pages that stay open and hear at once: how many one server holds, and how soon a message
arrives (contract, section 28).

    python -m loadtest.lines --lines 5000 --seconds 10 --url http://127.0.0.1:8941,http://127.0.0.1:8942

Makes its own people in the database of DATABASE_URL, which must be the one of the servers.
60 of them write to one shop, each once a second; the shop's page hears all of it. Start the
servers with APP_ENV=development, RATE_LIMIT_ENABLED=false and a high LIVE_CONNECTIONS.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import time
import uuid
from datetime import timedelta
from typing import Any

import httpx
from sqlalchemy import insert
from websockets.asyncio.client import ClientConnection, connect

from app.core import clock, security
from app.core.types import ts
from app.db.session import SessionLocal
from app.models import AuthSession, User

WRITERS = 60


def _people(count: int) -> list[str]:
    now = clock.utcnow()
    people = [(uuid.uuid4(), uuid.uuid4()) for _ in range(count)]
    person = {"last_name": "-", "password_hash": "!", "created_at": now, "verified_at": now}
    session = {"number": 0, "rotated_at": now, "created_at": now}
    session["expires_at"] = now + timedelta(days=1)
    with SessionLocal() as db:
        db.execute(
            insert(User),
            [{"id": a, "first_name": f"n{i}"} | person for i, (a, _) in enumerate(people)],
        )
        db.execute(insert(AuthSession), [{"id": b, "user_id": a} | session for a, b in people])
        db.commit()
    return [security.create_access_token(a, b) for a, b in people]


def _at(values: list[float], part: float) -> str:
    ordered = sorted(values)
    return f"{ordered[min(len(ordered) - 1, int(len(ordered) * part))] * 1000:.0f}"


async def _run(urls: list[str], count: int, seconds: int) -> None:
    tokens = await asyncio.to_thread(_people, count)
    lines: dict[int, ClientConnection] = {}
    gate, opened = asyncio.Semaphore(100), []

    async def open_page(i: int) -> None:
        async with gate:
            start = time.perf_counter()
            address = urls[i % len(urls)].replace("http", "ws", 1) + "/api/v1/live"
            line = await connect(address, compression=None, ping_interval=None)
            await line.send(json.dumps({"type": "hello", "token": tokens[i]}))
            assert json.loads(await line.recv()) == {"type": "ready"}
            opened.append(time.perf_counter() - start)
            lines[i] = line

    start = time.perf_counter()
    await asyncio.gather(*(open_page(i) for i in range(count)))
    took = time.perf_counter() - start
    print(
        f"{count} pages open in {took:.1f} s, each in {_at(opened, 0.5)} ms (p95 {_at(opened, 0.95)})"
    )

    async with httpx.AsyncClient(timeout=30) as http:

        async def post(i: int, path: str, body: dict[str, Any]) -> Any:
            headers = {"Authorization": f"Bearer {tokens[i]}", "Idempotency-Key": str(uuid.uuid4())}
            url = f"{urls[i % len(urls)]}/api/v1{path}"
            return (await http.post(url, json=body, headers=headers)).raise_for_status().json()

        place = {"lat": 33.5138, "lng": 36.2765}
        shop = await post(0, "/providers", {"name": "فرن", "kind": "bakery"} | place)
        now = clock.utcnow()
        offer = {
            "provider_id": shop["id"],
            "offer_type": "sale",
            "title": "خبز",
            "category": "bread",
            "price": "50.00",
            "original_price": "100.00",
            "quantity": 20,
            "pickup_start": ts(now - timedelta(minutes=1)),
            "pickup_end": ts(now + timedelta(hours=5)),
        }
        listing = await post(0, "/listings", offer)
        sent: dict[str, float] = {}
        arrived: list[float] = []
        answered: list[float] = []

        async def shop_page() -> None:
            async for text in lines[0]:
                word = json.loads(text)
                if word["type"] == "message":
                    arrived.append(time.perf_counter() - sent[word["message"]["client_id"]])

        async def writer(i: int) -> None:
            talk = await post(i, "/conversations", {"listing_id": listing["id"]})
            await asyncio.sleep(i / WRITERS)
            until = time.perf_counter() + seconds
            while time.perf_counter() < until:
                number = str(uuid.uuid4())
                sent[number] = start = time.perf_counter()
                body = {"client_id": number, "content": "مرحبا، في خبز؟"}
                await post(i, f"/conversations/{talk['id']}/messages", body)
                answered.append(time.perf_counter() - start)
                await asyncio.sleep(1)

        ear = asyncio.create_task(shop_page())
        await asyncio.gather(*(writer(i) for i in range(1, WRITERS + 1)))
        await asyncio.sleep(1)
        ear.cancel()
        print(
            f"{len(answered)} messages: on the other screen after {_at(arrived, 0.5)} ms"
            f" (p95 {_at(arrived, 0.95)}, longest {_at(arrived, 1)}), {len(arrived)} arrived;"
            f" answer to the writer {_at(answered, 0.5)} ms (p95 {_at(answered, 0.95)})"
        )
    await asyncio.gather(*(line.close() for line in lines.values()))


if __name__ == "__main__":
    options = argparse.ArgumentParser(description=__doc__)
    options.add_argument("--url", default="http://127.0.0.1:8000")
    options.add_argument("--lines", type=int, default=2_000)
    options.add_argument("--seconds", type=int, default=10)
    given = options.parse_args()
    asyncio.run(
        _run(given.url.rstrip("/").split(","), max(given.lines, WRITERS + 1), given.seconds)
    )
