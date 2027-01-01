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
| `users` | accounts | a phone number or address belongs to the one account that **proved** it; others may have typed the same, which blocks nobody. `email` is what was typed, `email_key` the form that is the same for every way to write one mailbox. Leaving the app erases name, alias, phone, e-mail, password and the link to Google and keeps the row |
| `sessions` | one row per signed-in phone | stores the number of the valid refresh token, not the token |
| `sign_in_codes` | codes to get in with an address, whether or not an account has it | the digits are derived from the id and a secret, never stored. Wrong tries are counted per network, under a keyed hash; deleted after 8 days |
| `account_codes` | codes of sign-ups with a password | the same |
| `devices` | push tokens | |
| `notices` | the inbox in the app and under the bell of the website | deleted after 90 days |
| `follows` | which shops somebody wants to hear of | only shops, never homes |
| `alert_settings` | on or off, the greatest distance, and the point it is counted from | the point is rounded to about a hundred metres, shown to nobody else, and removed with the account |
| `shop_news` | one row for each shop with followers: what it has put up and nobody has heard of yet | so that several offers in a row become one notice |
| `blocks` | who does not want to deal with whom | works in both directions |
| `audit` | what administrators read and did | |

## Giving

| Table | Holds | Worth knowing |
|---|---|---|
| `providers` | businesses, and one `individual` provider per person who gives from home | a home has no name (a check constraint). Also the numbers of the badge: `deals_count`, `people_count`, `last_deal_at`, `last_upheld_at`; and since when the business has to be verified (`verify_from`). `address` holds the parts, `address_note` the line made of them, `street_key` the street in one spelling |
| `verifications` | requests to be checked, about a person or a business | one open request each (a unique index); `move` when a verified business asks to stand somewhere else |
| `geo_streets` | the streets of the country, one row each with all its pieces | from OpenStreetMap, or learned from a verified shop; nothing about people |
| `deal_pairs` | how often a provider gave to a person | makes "how many different people" cheap; never shown |
| `provider_members` | owner and staff of a business | |
| `media` | pictures | three WebP sizes named after the id; no location data |
| `media_files` | the pictures themselves, only with `STORAGE_PROVIDER=database` | for trials and very small installs |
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

`provider_checked` and the shown name are copied onto the offers as well, so that a card
needs no join. A change of the mark or of an alias rewrites the live offers of that
provider in the same transaction.

## Taking

| Table | Holds | Worth knowing |
|---|---|---|
| `claims` | one person's right to units of an offer | states `awaiting_giver`, `reserved`, `completed`, `cancelled`, `expired` |
| `carriers` | shipping companies, entered by an administrator | never deleted, only switched off: a claim keeps the company it has. A claim keeps name, phone and address of whoever receives it in `claims.delivery`, which is cleared 48 hours after the end |
| `handover_presence` | what the receiver's screen shows right now | unlogged: a crash empties it and the phones fill it again |
| `handover_events` | the answer given to each handover attempt | a repeated attempt gets the same answer |

| `invoices` | one sheet for every handover or payment with a total | `content` is what was true that day and never changes, except that a deleted account leaves "—" for its name. `seq` counts for each provider (`providers.invoice_seq`) without a gap; `code` is what the square on the paper holds |
| `invoice_pulls` | who took a sheet out as PDF, when, in which language | one row for each time |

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

## Products and the market

| Table | Holds | Worth knowing |
|---|---|---|
| `products` | the fixed list to choose from | entries are stopped, not deleted |
| `product_names` | what people type, once per spelling and category | an administrator links a name to a product; the offers follow |
| `market_facts` | one row per offer that ended | **no id of a person, a business or an offer**: day, hour, governorate, area, kind of business, category, product, prices, quantities |
| `search_facts` | how often a word was looked for, and found | per day and governorate, without who |
| `market_groups` | the figures of a closed month, per group | written once; with the number of different givers and the largest share of one giver, which decide what may be exported |
| `market_months` | months that are closed | |

Administrators see `market_facts` added up. What leaves the house is
`GET /admin/insights/export` alone: closed months, and only groups that nobody can be read
out of (contract 14.5).

## Talking

`conversations` (one per listing and receiver), `messages`, `conversation_reads` (each
member of a business has an own mark). `chat_open` on a person and on a business says whether
others may write. `online` (unlogged) holds who has a page open at which server, and until
when that is true without a new sign of life.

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
| `0008_trust` | badge, alias, verification; counts every handover that already happened |
| `0009_products` | the list of products and the names people type |
| `0010_market` | facts, searches, closed months |
| `0011_sign_in` | codes and Google; one proven owner per mailbox: of two accounts that proved the same Gmail mailbox in two spellings, the older one keeps the address |
| `0012_media_files` | a table for pictures, empty unless `STORAGE_PROVIDER=database` |
| `0013_delivery` | `listings.delivery` (`{pickup, fee}` or nothing) and `claims.delivery` (`{address, phone, fee}`), which the worker clears 48 hours after the claim has closed |
| `0014_streets` | addresses in parts, `geo_streets`, every shop findable by its place, requests to move; tells the planner what folding a name really costs |
| `0015` to `0018` | complaints, portions paid for others, the line, a third place |
| `0019_invoices` | `invoices`, `invoice_pulls`, `providers.billing`, `providers.invoice_seq`, `users.bill_to` |
| `0020_live_chat` | `users.chat_open`, `providers.chat_open`, and who has a page open (`online`) |
| `0021_shop_alerts` | `follows`, `alert_settings`, `shop_news` |
| `0022_shipping` | `carriers`, `listings.carriers`, and with which company a claim travels, since when and under which number |

`alembic upgrade head` takes a lock, so several containers can start at the same time.
