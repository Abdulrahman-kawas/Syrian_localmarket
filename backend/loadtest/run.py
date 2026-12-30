"""People browsing, as fast as the server answers. No waiting between requests, so 32
clients stand for far more real people.

    python -m loadtest.run --url http://127.0.0.1:8000 --clients 32 --seconds 60

Four of five requests ask for the list of offers, one of five for the map, from places
all over Syria in proportion to the size of the towns. Every client is signed in, with a
code that only a development server without a mail service shows. Start the server with
APP_ENV=development, EMAIL_PROVIDER=none and RATE_LIMIT_ENABLED=false, because everything
comes from one address.
"""

from __future__ import annotations

import argparse
import gzip
import http.client
import json
import multiprocessing
import random
import statistics
import sys
import threading
import time
from collections import defaultdict
from typing import Any
from urllib.parse import urlencode, urlsplit

from app.geo.places import Place
from app.reference import CATEGORIES
from loadtest.seed import _near, _towns

API = "/api/v1"
WORDS = ("خبز", "الرز", "كبه", "بندورة", "فستق", "لبنة", "مشمش", "سمك")
# (name, share). What is not named here is the plain list of nearest offers.
FEED_KINDS = (
    ("nearest", 50),
    ("next page", 15),
    ("free only", 12),
    ("category", 10),
    ("search", 6),
    ("discount", 4),
    ("ending soon", 3),
)
Sample = tuple[str, float, int, int]  # kind, seconds, status, compressed bytes


class _Person:
    """One client: a phone somewhere in Syria with one open connection."""

    def __init__(self, base: str, seed: int) -> None:
        self._rng = random.Random(seed)  # noqa: S311 - repeatable traffic
        self._towns: list[Place] = _towns(self._rng, 500)
        address = urlsplit(base)
        self._connection = http.client.HTTPConnection(
            address.hostname or "127.0.0.1", address.port, timeout=30
        )
        self._cursor: tuple[dict[str, Any], str] | None = None
        self._headers = {"Accept-Encoding": "gzip"}
        self._headers["Authorization"] = f"Bearer {self._sign_in(seed)}"
        self._connection.close()  # the server would, while everybody waits for the start

    def _sign_in(self, seed: int) -> str:
        # Somebody new each time: an address gets five codes a day.
        who = {"email": f"loadtest.{seed}.{time.time_ns()}@example.com", "locale": "ar"}
        code = self._post("/auth/email/start", who)["dev_code"]
        answer = {**who, "code": code, "first_name": "زائر", "last_name": "تجربة"}
        return str(self._post("/auth/email/verify", answer)["access_token"])

    def _post(self, path: str, body: dict[str, Any]) -> Any:
        headers = {"Content-Type": "application/json"}
        self._connection.request("POST", API + path, json.dumps(body), headers)
        answer = self._connection.getresponse()
        text = answer.read().decode()
        if answer.status >= 300:
            raise SystemExit(f"Cannot sign in: {answer.status} {text}")
        return json.loads(text)

    def request(self) -> tuple[str, str]:
        lat, lng, _ = _near(self._rng, self._rng.choice(self._towns))
        if self._rng.random() < 0.2:
            return self._map(lat, lng)
        names, shares = zip(*FEED_KINDS, strict=True)
        kind = self._rng.choices(names, shares)[0]
        query: dict[str, Any] = {"lat": round(lat, 5), "lng": round(lng, 5), "limit": 20}
        if kind == "next page" and self._cursor:
            query = {**self._cursor[0], "cursor": self._cursor[1]}
        elif kind == "free only":
            query["offer_type"] = "free"
        elif kind == "category":
            query["category"] = self._rng.choice(CATEGORIES).slug
        elif kind == "search":
            query["q"] = self._rng.choice(WORDS)
        elif kind == "discount":
            query["sort"] = "discount"
        elif kind == "ending soon":
            query["sort"] = "ending_soon"
        else:
            kind = "nearest"
        self._last = query
        return f"feed: {kind}", f"{API}/listings?{urlencode(query)}"

    def _map(self, lat: float, lng: float) -> tuple[str, str]:
        zoom = self._rng.choice((6, 8, 10, 11, 12, 13, 14, 15))
        # A phone held upright shows about 1.5 by 3 tiles of 256 points.
        width = 360 / 2**zoom * 1.5
        box = (lng - width / 2, lat - width * 0.8, lng + width / 2, lat + width * 0.8)
        query = {"bbox": ",".join(f"{v:.5f}" for v in box), "zoom": zoom}
        return "map", f"{API}/map?{urlencode(query)}"

    def ask(self) -> Sample:
        kind, path = self.request()
        began = time.perf_counter()
        try:
            self._connection.request("GET", path, headers=self._headers)
            answer = self._connection.getresponse()
            raw = answer.read()
            status = answer.status
        except (OSError, http.client.HTTPException):
            self._connection.close()
            return kind, time.perf_counter() - began, 0, 0
        took = time.perf_counter() - began
        if kind == "feed: nearest" and status == 200 and self._rng.random() < 0.3:
            body = gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw
            cursor = json.loads(body)["next_cursor"]
            self._cursor = (self._last, cursor) if cursor else None
        return kind, took, status, len(raw)


def _browse(base: str, seeds: list[int], begin: float, end: float, results: Any) -> None:
    samples: list[Sample] = []

    def one(seed: int) -> None:
        person = _Person(base, seed)
        time.sleep(max(0.0, begin - time.time()))
        mine = []
        while time.time() < end:
            mine.append(person.ask())
        samples.extend(mine)

    threads = [threading.Thread(target=one, args=(seed,)) for seed in seeds]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    results.put(samples)


def _line(name: str, samples: list[Sample]) -> str:
    times = sorted(sample[1] * 1000 for sample in samples)
    at = [times[min(len(times) - 1, int(len(times) * share))] for share in (0.5, 0.95, 0.99)]
    size = statistics.mean(sample[3] for sample in samples) / 1024
    largest = max(sample[3] for sample in samples) / 1024
    return (
        f"{name:<18}{len(samples):>8}{at[0]:>9.0f}{at[1]:>9.0f}{at[2]:>9.0f}"
        f"{size:>10.1f}{largest:>10.1f}"
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--clients", type=int, default=32)
    parser.add_argument("--seconds", type=float, default=60)
    parser.add_argument("--processes", type=int, default=2)
    chosen = parser.parse_args()

    results: Any = multiprocessing.Queue()
    begin = time.time() + 6  # everybody is ready by then
    end = begin + chosen.seconds
    groups = [
        list(range(chosen.clients))[number :: chosen.processes]
        for number in range(chosen.processes)
    ]
    running = [
        multiprocessing.Process(target=_browse, args=(chosen.url, group, begin, end, results))
        for group in groups
    ]
    for process in running:
        process.start()
    samples: list[Sample] = [sample for _ in running for sample in results.get()]
    for process in running:
        process.join()

    by_kind: dict[str, list[Sample]] = defaultdict(list)
    for sample in samples:
        by_kind[sample[0]].append(sample)
    failed = [sample for sample in samples if sample[2] != 200]
    print(
        f"{'':<18}{'requests':>8}{'p50 ms':>9}{'p95 ms':>9}{'p99 ms':>9}{'avg KB':>10}{'max KB':>10}"
    )
    for kind in sorted(by_kind):
        print(_line(kind, by_kind[kind]))
    feed = [sample for sample in samples if sample[0].startswith("feed")]
    print(_line("all lists", feed))
    print(_line("everything", samples))
    print(
        f"\n{chosen.clients} clients, {chosen.seconds:.0f} s:"
        f" {len(samples) / chosen.seconds:.0f} requests per second, {len(failed)} errors"
        + (f" {sorted({sample[2] for sample in failed})}" if failed else "")
    )
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
