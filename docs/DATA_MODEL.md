# Data model

The definitions are in `backend/app/models`, the history in `backend/alembic/versions`.
`alembic check` finds no difference between the two; `tests/test_migrations.py` proves it
for an empty database and for one of the first version with data in it.

```mermaid
erDiagram
    users ||--o{ sessions : "signs in"
    users ||--o{ providers : owns
    providers ||--o{ provider_members : "has staff"
    users ||--o{ provider_members : "works for"
    providers ||--o{ listings : offers
    listings ||--o{ claims : "is asked for"
    users ||--o{ claims : makes
    listings ||--o{ custody_events : "has one chain"
    claims |o--o{ custody_events : "appears in"
    users ||--o{ party_snapshots : "was at a moment"
    claims ||--o| handover_presence : "shows now"
    claims ||--o{ handover_events : "was finished by"
    listings ||--o{ conversations : about
    conversations ||--o{ messages : holds
    users ||--o{ media : uploads
    claims |o--o{ reports : about
```

Ids are UUIDv7, so they grow with time. All times are `timestamptz` in UTC. Prices are
`numeric` in new Syrian pounds.

## People

| Table | Holds | Worth knowing |
|---|---|---|
| `users` | accounts | phone and e-mail are unique among **verified** accounts only, so an unfinished sign-up blocks nobody. Leaving the app erases name, phone, e-mail and password and keeps the row |
| `sessions` | one row per signed-in phone | stores the number of the valid refresh token, not the token |
| `account_codes` | codes that were sent | the digits are derived from the id and a secret, never stored |
| `devices` | push tokens | |
| `notices` | the inbox in the app | deleted after 90 days |
| `blocks` | who does not want to deal with whom | works in both directions |
| `audit` | what administrators read and did | |

## Giving

| Table | Holds | Worth knowing |
|---|---|---|
| `providers` | businesses, and one `individual` provider per person who gives from home | a home has no name (a check constraint) |
| `provider_members` | owner and staff of a business | |
| `media` | pictures | three WebP sizes named after the id; no location data |
| `listings` | offers | also the batch that every portion is traced through |

`listings` repeats name, kind, governorate and area of its provider, so the feed reads one
table. Positions exist three times, on purpose:

| Column | Meaning |
|---|---|
| `lat`, `lng` | the exact pickup point. For a home it leaves the server only for an accepted claim, for the giver's own side and for administrators |
| `public_lat`, `public_lng` | what everybody may see: the point itself for a business, the middle of a 500 m cell for a home |
| `geo`, `tile_x`, `tile_y` | made from the public point, for the feed and the map |

`qty_total - qty_reserved - qty_handed` is what is left; a check constraint keeps the sum
possible.

## Taking

| Table | Holds | Worth knowing |
|---|---|---|
| `claims` | one person's right to units of an offer | states `awaiting_giver`, `reserved`, `completed`, `cancelled`, `expired` |
| `handover_presence` | what the receiver's screen shows right now | unlogged: a crash empties it and the phones fill it again |
| `handover_events` | the answer given to each handover attempt | a repeated attempt gets the same answer |

These indexes are the promise "one portion, one person":

| Index | Refuses |
|---|---|
| `uq_claims_unit` | two people on the same portion of a free offer |
| `uq_claims_person_listing` | a second portion of the same free offer for one person |
| `uq_claims_one_free` | two open free claims of one person |

## The custody record

`custody_events` is one chain per listing, append-only. Triggers refuse `UPDATE`, `DELETE`
and `TRUNCATE`. Each row keeps the exact text of what happened in `body`, and

```
hash = sha256(hash of the row before + body)       the first one starts from 32 zero bytes
```

Names and phone numbers are not in the chain. It holds the id and a keyed digest of a row
in `party_snapshots`, which is how the person was at that moment. The key of the digest is
stored in that row. When contact data is erased later, the key goes with it: the chain
stays complete and valid, and the digest cannot be used for guessing.

`custody.chain_is_valid` recomputes everything: links, columns beside the text, and the
people. A trace in the admin web shows the result.

What it does not protect against: somebody with full rights on the database can remove the
triggers and rewrite a whole chain with new hashes. An anchor outside the database would
show that; it is not built.

`reports` holds complaints, including the ones the system opens itself (a disputed
handover, a late proof in conflict, a giver who is absent again).

## Talking

`conversations` (one per listing and receiver), `messages`, `conversation_reads` (each
member of a business has an own mark).

## Machinery

| Table | Holds |
|---|---|
| `jobs` | messages for the outside world, until they are sent; dead ones stay visible |
| `worker_beat` | when the worker was last seen |
| `rate_hits` | request counters, unlogged; keys are keyed hashes, not addresses or numbers |
| `legacy_rows` | rows of the first version that have no place in this one |

## Migrations

| Revision | Does |
|---|---|
| `0001_initial`, `0002_user_location` | the first version |
| `0003_platform` | Arabic search functions, the Syrian date, request counters |
| `0004_marketplace` | this data model; old rows are carried over, old transactions become `legacy` events |
| `0005_lookup_indexes` | nearest offers within a governorate, finding people and shops by name |
| `0006_map_index` | counting offers per map tile from the index alone |
| `0007_category_index` | nearest offers of one category, however rare |

`alembic upgrade head` takes a lock, so several containers can start at the same time.
