# Architecture

One API, one background worker, one PostgreSQL. Nothing else is required.

```mermaid
flowchart LR
    M["Mobile app<br/>Expo, Arabic and English"] --> API
    W["Admin web<br/>React"] --> API
    API["API<br/>FastAPI, any number of copies"] --> PG[("PostgreSQL 16 + PostGIS")]
    API --> ST["Pictures<br/>disk, S3, Azure Blob or, for trials, the database"]
    WK["Worker<br/>python -m app.worker"] --> PG
    WK --> N["E-mail, WhatsApp, push"]
    M --> T["Map tiles<br/>OpenFreeMap"]
```

The interface between the parts is [CONTRACT.md](CONTRACT.md). Where a rule or number is
explained there, it is not repeated here.

## Principles

1. **PostgreSQL is the only source of truth.** Offers, claims, the custody record, jobs,
   request counters and what a receiver's screen shows all live there. There is no queue
   or cache server whose content could disagree with it. Redis is optional and only counts
   requests.
2. **The database enforces what must never go wrong.** One portion belongs to one person
   because of a unique index, not because of an `if`. The custody record cannot be changed
   because of triggers.
3. **The API checks every deadline itself.** The worker ends old claims so that lists look
   right and messages go out. If it stands still, messages are late, but nobody can use an
   expired claim.
4. **Outside services are adapters** behind small interfaces, chosen by one environment
   key each. Without any of them the system runs; codes are then shown in the answer
   (development only).
5. **Time comes from one function**, `app.core.clock.utcnow`. "Today" is a day in
   Asia/Damascus. Tests move this clock instead of sleeping.

## Backend

| Layer | Folder | Rule |
|---|---|---|
| Routes | `app/api` | read the request, call one service, name the response shape |
| Services | `app/services` | all rules, all transactions |
| Shapes | `app/schemas` | exactly the contract; response fields have no defaults, so a forgotten one is an error |
| Tables | `app/models` | columns, constraints, indexes |
| Tools | `app/core`, `app/geo`, `app/media` | know nothing about offers or claims |
| Adapters | `app/providers` | know nothing about the rest of the app |

Requests are handled by synchronous code in worker threads, with one database session per
request. Several copies of the API can run side by side: they share nothing but the
database and the picture store.

### Claims and locks

`app/services/lifecycle.py` is the state machine. Every change of a claim, of the stock or
of a listing's status passes through it.

Locks are always taken in the same order, so two requests cannot wait for each other:

```
listing  ->  claim  ->  custody record  ->  providers and users
```

A claim request locks the listing row, ends overdue claims on it, checks the rules of
contract section 7 in their order, takes the smallest free portion number and writes the
custody event, all in one transaction. `tests/test_races.py` lets 64 people ask for one
portion at the same moment and checks that exactly one gets it.

### Handover

`app/services/handover.py`. `_judge` decides whether a proof is good at a given moment and
changes nothing but counters of wrong tries. `finish` (online) and `sync` (the giver was
offline) decide what follows. `app/core/proof.py` holds the numbers and signatures, checked
against [contract/vectors.json](contract/vectors.json), which the mobile tests read as well.

### "Near me"

`app/services/feed.py` walks a spatial index outwards from the person and stops when the
page is full. The cost depends on the page, not on the number of offers. Pages continue by
distance. Two offers are never equally far away, because each search point is moved by less
than a metre, always the same way for the same offer.

Free food, a governorate and a category have indexes of their own for this walk. Other rare
filters could make it long, so it gives up after 5,000 and then 50,000 neighbours and
returns a cursor to go on from there. A rare word is looked up in the word index
instead.

### Map

`app/services/map.py`. Far out it counts offers per tile from one index, without reading
the table, and keeps each tile's counts for 30 seconds in memory. Close up it returns
places: a business is one place, and all homes of a 500 m cell are one place.

### Before signing in

`app/services/teasers.py` answers visitors. The answers are the same for everybody and may
be kept by a CDN; the server keeps them for a minute as well (`app/core/kept.py`).

### Trust and names

A card shows the badge of its giver: one read of `providers` by primary key per page, never
one per card. The numbers behind it change with every handover, under the lock of the
provider (`app/services/trust.py`). An alias is the shown name everywhere, and the custody
record keeps both (`app/services/alias.py`).

### The market

`app/services/market.py` turns every offer that has ended into one row without anybody's
name, and closes months. `app/services/insights.py` decides what may leave the house: a row
that stands for too few givers is added to "others", and so is a second one when the first
could be found by subtraction.

### Search in Arabic

Titles are indexed by an SQL function that removes vowel marks, unites spelling variants
(أ إ آ ا, ة ه, ى ي), turns Arabic digits into Latin ones and also stores each word without
its article. `app/core/arabic.py` does the same to what people type. `tests/test_arabic.py`
compares the two on 4,000 random texts. A short list of other names for the same food (رز
and أرز, بندورة and طماطم) is applied to the query only.

### Where something is

`app/geo` answers "which governorate, which country, which town" from files in memory.

| File | Source | Used for |
|---|---|---|
| `governorates.json` | geoBoundaries | the 14 governorates |
| `countries.json` | Natural Earth | the country name on the "not supported" screen |
| `places.csv` | 176 towns and quarters | area names, moving the map |

About half of the places have coordinates from a data set derived from GeoNames. The others
were placed by hand and checked only for lying in the right governorate (or within 5 km of
it). They name areas; they are not addresses.

### The live line

`app/live` and `app/api/live.py` (contract section 28). Each open page holds one WebSocket. It
carries hints only ("there is a new message in this conversation", with the message); writing,
reading and keeping go over the ordinary routes, so the database stays the only source of
truth and a broken line loses nothing. A route tells `signals`, after its transaction; the
servers pass it to one another through PostgreSQL (`NOTIFY`), and each `hub` hands it to the
pages that hang on it. One connection per process listens; the pages themselves hold none.
Every notice goes the same way once it is committed (`services/notices.py`), also from the
worker, which has no pages of its own and only tells.

### Worker

`app/worker.py` runs duties at their own pace: send due messages (1 s), end overdue claims
(5 s), give new titles their product name (5 s), end old offers (10 s), sign of life
(10 s), carry a new link between a name and a product to the offers (30 s), write market
facts (1 min), remind businesses of their verification (10 min), sweep (10 min), close
months (1 h). Work for the outside
world is a row in `jobs`, written in the same transaction as the event that caused it. A
job is leased for 90 seconds and tried 8 times; then it is marked dead and shows up in the
admin web. Several workers can run at the same time. A new offer of a shop that people follow
is such a job, too: it tells them in steps of a thousand and keeps how far it got.

## Clients

The mobile app (`mobile/`) and the admin web (`admin-web/`) talk to the API only, except
for map tiles, which the app loads from the address in `GET /config`. No client contains a
secret. Open screens ask again every few seconds (contract section 8.3). Only the
website has an open line to the server, for the chat and the notices.

## Growing

Nothing here is needed at the start. The measured numbers are in
[PERFORMANCE.md](PERFORMANCE.md); the steps below are plans, not tested set-ups.

| Sign | Step |
|---|---|
| More than 60 % of the database connections in use | PgBouncer (`DB_PGBOUNCER=true`, `MIGRATION_DATABASE_URL`) |
| API processors busy | more copies of the API |
| More than 5,000 open pages in one process | more processes or copies; `LIVE_CONNECTIONS` |
| Map answers slower than 150 ms | a table with counts per tile, kept up to date by the worker |
| Database processor above 60 % | a read copy for the feed and the map |
| Custody record above 100 million rows | partitions per month |
| A second country | its outlines in `app/geo`, its code in `SUPPORTED_COUNTRIES`, its currency |
