# Performance

Measured, not promised. Every number says how it was made; what is only an estimate is
marked as such.

## The target

300,000 live offers, 32 clients, 60 seconds, server and clients on one machine with 4
processors: at least 150 requests a second, 95 of 100 answers within 250 ms, a page of 20
offers no larger than 15 KB compressed.

## The result

| Run | Code | Requests | Per second | Median | p95 | p99 | Errors |
|---|---|---|---|---|---|---|---|
| 30 Dec 2026, 13:13, 40 s | as it is now: signed in, with trust on every card | 11,297 | 282 | 103 ms | 212 ms | 310 ms | 0 |
| 30 Dec 2026, 13:14, 40 s | migration 0007, everybody a visitor | 10,053 | 251 | 107 ms | 297 ms | 430 ms | 0 |
| 30 Dec 2026, 07:41, 60 s | migration 0007 | 20,012 | 334 | 82 ms | 218 ms | 303 ms | 0 |
| 30 Dec 2026, 07:42, 60 s | migration 0007 | 18,958 | 316 | 87 ms | 232 ms | 321 ms | 0 |
| 28 Dec 2026, 08:31, 60 s | before migration 0007 | 25,318 | 422 | 62 ms | 194 ms | 298 ms | 0 |
| 28 Dec 2026, 08:33, 60 s | before migration 0007 | 25,113 | 419 | 66 ms | 196 ms | 288 ms | 0 |

The present code meets the target. **Numbers from different hours cannot be compared**: the
machine is shared, and the same old code reached 334 requests a second in the morning of 30
December and between 225 and 306 around noon, when other programs were busy on it. In the
worst of these runs its p95 was 340 ms, above the target.

What the lists cost now was therefore measured in another way: one client puts every
question to both versions, one right after the other, 1,500 times.

| Request | Median, migration 0007 | Median, now |
|---|---|---|
| everything | 11.4 ms | 12.2 ms |
| nearest offers | 11.0 ms | 11.8 ms |
| word search | 17.4 ms | 18.1 ms |
| largest discount | 20.1 ms | 18.6 ms |
| map | 13.7 ms | 15.5 ms |

Looking up who is asking, whom they have blocked and the badges of 20 givers would have cost
5 ms. Most of it was won back elsewhere, see "Where the time goes".

By kind of request, run of 30 December, 07:41 (migration 0007):

| Request | Count | Median | p95 | Average size | Largest |
|---|---|---|---|---|---|
| nearest offers | 8,084 | 81 ms | 215 ms | 1.7 KB | 2.0 KB |
| the next page | 2,373 | 80 ms | 204 ms | 1.7 KB | 1.9 KB |
| free offers only | 1,939 | 81 ms | 222 ms | 1.7 KB | 2.0 KB |
| one category | 1,612 | 81 ms | 211 ms | 1.7 KB | 2.1 KB |
| word search | 988 | 88 ms | 214 ms | 1.8 KB | 2.0 KB |
| largest discount | 624 | 103 ms | 254 ms | 1.7 KB | 2.0 KB |
| ending soon | 516 | 85 ms | 210 ms | 2.2 KB | 2.3 KB |
| map | 3,876 | 81 ms | 229 ms | 5.5 KB | 46.8 KB |

The times contain a lot of waiting: 32 clients that never pause keep all 4 processors busy.
One client alone, on the same data, waits 8 to 9 ms in the middle and about 20 ms at p95.

## How many people at the same time

Measured on 1 January 2027 with `loadtest.day`: 100,334 accounts and 430,000 live offers in the
database, and people who do what people do, with the pauses people make. Of a hundred, 70 look
around (a step every 7 s), 18 write with a shop (their page asks every 6 s) and 12 stand in front
of it with the number on their screen (every 4 s); some reserve and cancel. One machine with 4
processors held everything: four copies of the server, the worker, PostgreSQL and the people.

| People online | Requests a second | Median | p95 | p99 | Failed |
|---|---|---|---|---|---|
| 500 | 102 | 12 ms | 28 ms | 41 ms | 0 |
| 1,000 | 197 | 12 ms | 32 ms | 50 ms | 0 |
| 1,500 | 293 | 55 ms | 253 ms | 337 ms | 0 |
| 2,000 | 360 | 745 ms | 1.8 s | 2.2 s | 0 |
| 4,000 (far too many) | 548 | 5.0 s | 5.2 s | 5.3 s | 33 %, each a plain "try again" |
| 500, right after the 4,000 | 102 | 11 ms | 28 ms | 42 ms | 0 |

So this one machine is comfortable up to about 1,500 people **in the same moment**. How many
accounts that means is an estimate: if one or two of a hundred are online at the busiest
minute, 100,000 accounts are 1,000 to 2,000 people. More machines carry more; the database
becomes the limit last, and then a read copy or a larger one helps.

**What this found.** Before the fix of the same day, 1,500 people brought errors: a request took
its connection in one thread and went on in another, so the requests without a connection
filled all threads while those with one waited for a thread. Now no more come in than can be
served, the others queue without holding anything, and after 5 seconds they get a 503 with
`Retry-After` (`app/db/session.py`, `tests/test_busy.py`).

Not measured: pictures, e-mails with the codes, a real network in between, and handovers. One
copy that gets most of the connections was slow at 1,000 people already (median 35 to 206 ms),
so the load balancer has to deal them out evenly.

```bash
python -m loadtest.seed --listings 430000        # about 100,000 people, 100 s
for port in 8941 8942 8943 8944; do
  RATE_LIMIT_ENABLED=false DB_POOL_SIZE=6 DB_MAX_OVERFLOW=6 uvicorn app.main:app --port $port --no-access-log &
done
python -m loadtest.day --people 500,1000,1500 --seconds 20 \
  --url http://127.0.0.1:8941,http://127.0.0.1:8942,http://127.0.0.1:8943,http://127.0.0.1:8944
```

## Pages that stay open

Measured on 1 January 2027 with `loadtest.lines`, on the same machine: pages with the chat's
line open (contract section 28), and 60 people who each write once a second to one shop, whose
page hears all of it. Two processes of the server.

| | 5,000 open pages |
|---|---|
| Opening all of them | 8.5 to 9.2 s |
| Memory | about 50 KB a page |
| A message on the other screen after | 17 to 21 ms (p95 25 to 60, longest 269) |
| Messages that did not arrive | 0 of 480 to 590 |
| Processor, each process | 35 % while writing, 2 % while idle |

Before, a page in a conversation asked every 6 seconds, which for 5,000 pages is about 830
requests a second, more than this machine can answer (see above); now it asks only when there is
something. Not measured: real networks, and servers on several machines.

```bash
for port in 8941 8942; do
  RATE_LIMIT_ENABLED=false uvicorn app.main:app --port $port --no-access-log \
    --ws-max-size 16384 --ws-per-message-deflate false &
done
python -m loadtest.lines --lines 5000 --seconds 10 --url http://127.0.0.1:8941,http://127.0.0.1:8942
```

## The set-up

| | |
|---|---|
| Machine | virtual machine, 4 processors (Intel Xeon, 2.1 GHz), 15 GB memory |
| Shared | **clients, API and PostgreSQL used the same 4 processors** |
| Server | 4 uvicorn processes, `RATE_LIMIT_ENABLED=false`, `APP_ENV=development` |
| Database | PostgreSQL 16.16 with PostGIS 3.4, settings as installed (`shared_buffers` 128 MB) |
| Data | 300,000 offers, all live; 96,840 givers (27,234 businesses, 69,606 homes); 69,607 people; database 373 MB, of it 141 MB table `listings` and 175 MB its indexes |
| Clients | 32 in 2 processes, each with one open connection, no pause between requests |
| Requests | 80 % lists (half of them the plain nearest list), 20 % map at all zoom levels, from towns all over Syria in proportion to their size |

What this does **not** show: no network lies between client and server, no claims are made
while people browse, no pictures are served, and the request limits are off because
everything comes from one address.

## Do it again

In `backend/`, with PostgreSQL running and `requirements-dev.lock` installed:

```bash
psql postgresql://localmarket:localmarket@localhost/postgres \
  -c 'DROP DATABASE IF EXISTS lm_bench' -c 'CREATE DATABASE lm_bench'
export DATABASE_URL=postgresql+psycopg2://localmarket:localmarket@localhost:5432/lm_bench
alembic upgrade head
python -m loadtest.seed --listings 300000        # under a minute
RATE_LIMIT_ENABLED=false uvicorn app.main:app --port 8941 --workers 4 --no-access-log
```

and in a second window

```bash
python -m loadtest.run --url http://127.0.0.1:8941 --clients 32 --seconds 60
```

Every client signs in first, with the code that only a development server without a mail
service shows.

The first offers end 30 minutes after filling, so run it at once or fill it again.

## Where the time goes

A request costs about 5 to 6 ms of processor time in Python and 4 ms in PostgreSQL
(measured before the map index of migration 0006). The processors are the limit, not the
disk and not locks. The clients of the test take part of them, too.

What made the difference:

| Change | Before | After |
|---|---|---|
| long statements of the list put together once per shape of a question, not once per question; one client, signed in | 15.8 ms | 11.3 ms |
| counting offers per map tile from an index alone, dense Damascus | 53 ms | 11 ms |
| the same for the whole country | 93 ms | 31 ms |
| tile counts kept 30 s in memory | every request counts | one request in 30 s per tile |
| one category, sorted by an index of its own (migration 0007), p95 over all categories and 6 towns, one request at a time | 232 ms | 8 ms |
| the same, sorted by discount | 441 ms | 18 ms |

The map of shops (contract 19), 200,000 shops and 60,000 streets, one request at a time,
p95 of 60 random places:

| Question | p95 |
|---|---|
| `/shops`, a quarter or the widest view | 23 ms |
| `/shops`, widest view, by name (before migration 0014 told the planner what folding a name costs: up to 690 ms) | 33 ms |
| `/shops/on-street` | 17 ms |
| `/geo/address` | 9 ms |
| `/geo/search` | 90 ms |

Still slow, one request at a time on the same data: a kind of business together with a
category and a price limit, sorted by discount (about 135 ms, up to 200 ms), and a rare
category inside a chosen governorate (up to 180 ms, by discount up to 310 ms).

The number of offers matters little for lists, because the search walks outwards and stops
after 20. It does matter for the map far out, which counts every offer it shows.

## Larger (estimates, not measured)

- **More people:** the API keeps nothing of its own, so more copies should carry more until
  the database is busy. At 4 ms each, 4 processors of PostgreSQL alone would end somewhere
  near 1,000 such requests a second.
- **More offers:** lists should stay about as they are into the millions, as long as the
  indexes fit in memory. The map far out reads index rows in proportion to the offers and
  would need a table of ready counts at some tens of millions.
- **More history:** old offers and claims are outside the indexes that lists use. The
  custody record grows for ever; at about 100 million rows, partitions by month make its
  care easier.
