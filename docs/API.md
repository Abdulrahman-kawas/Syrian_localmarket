# API

[CONTRACT.md](CONTRACT.md) is the definition: every field, rule, limit and error code.
This page is the overview. With `APP_ENV=development` the server also shows a page to try
everything at `http://localhost:8000/docs`; it does not exist in production.

- Base address: `/api/v1`. JSON in UTF-8, times in UTC, prices as strings in new Syrian
  pounds.
- Signed in: `Authorization: Bearer <access token>`, valid for 30 minutes. `/auth/refresh`
  gives the next one.
- `POST /listings` and `POST /claims` need an `Idempotency-Key` (a new UUID per form). The
  same key gives the same answer, so a phone may simply try again.
- Lists: `?limit=` (1 to 50) and `?cursor=` with the `next_cursor` of the answer before.
- Every error looks like this. Clients translate `code`; `message` is for logs.

```json
{"error": {"code": "ALREADY_TAKEN", "message": "Somebody was faster", "details": {}}}
```

An example, with the demo data (`python -m app.db.demo`):

```bash
curl 'http://localhost:8000/api/v1/listings?lat=33.51&lng=36.29&offer_type=free&limit=3'
```

Who may call: **-** everybody, **+** everybody, more for those signed in, **U** signed in,
**R** the receiver of the claim, **G** a member of the giving side, **E** either of them,
**A** administrators.

## Before signing in

| Request | Who | What |
|---|---|---|
| `GET /config` | - | names, map addresses, limits, public keys for QR codes |
| `GET /governorates` | - | the 14, with their number of offers |
| `GET /categories` | - | kinds of food |
| `GET /geo/coverage` | - | is this point supported, and in which governorate |
| `GET /geo/places` | - | towns by name or governorate |

## Accounts

| Request | Who | What |
|---|---|---|
| `POST /auth/signup` | - | new account; sends a code |
| `POST /auth/resend` | - | another code, after a minute |
| `POST /auth/verify` | - | code against tokens |
| `POST /auth/login` | - | phone or e-mail, and password |
| `POST /auth/refresh` | - | new tokens |
| `POST /auth/logout` | - | end this session |
| `POST /auth/password/forgot` | - | sends a code; the same answer whether the account exists or not |
| `POST /auth/password/reset` | - | new password with the code |
| `GET /users/me` | U | me, my businesses, numbers for badges |
| `PATCH /users/me` | U | name, language, governorate |
| `DELETE /users/me` | U | leave and be forgotten |
| `PUT /users/me/device` | U | push token of this phone |
| `GET /users/me/notices` | U | inbox |
| `POST /users/me/notices/read` | U | mark as read |
| `GET /blocks` | U | whom I blocked |
| `POST /blocks` | U | block the other side of a claim or conversation |
| `DELETE /blocks/{block_id}` | U | undo |

## Businesses and pictures

| Request | Who | What |
|---|---|---|
| `POST /providers` | U | open a business |
| `GET /providers/{provider_id}` | + | its page |
| `PATCH /providers/{provider_id}` | G | change it (owner) |
| `GET /providers/{provider_id}/members` | G | staff |
| `POST /providers/{provider_id}/members` | G | add by phone number (owner) |
| `DELETE /providers/{provider_id}/members/{user_id}` | G | remove (owner), or leave |
| `POST /media` | U | one picture; answers with three sizes |

## Offers

| Request | Who | What |
|---|---|---|
| `GET /listings` | + | near me, search, filters, four orders |
| `GET /map` | + | pins close up, counts further out |
| `POST /listings` | U | new offer; without `provider_id` it is a home offer |
| `GET /listings/mine` | U | my offers, live or past |
| `GET /listings/{listing_id}` | + | one offer |
| `PATCH /listings/{listing_id}` | G | change or pause |
| `PUT /listings/{listing_id}/stock` | G | what is really left on the shelf |
| `DELETE /listings/{listing_id}` | G | take it back |
| `POST /listings/{listing_id}/report` | U | something is wrong with this offer |

## Claims and handover

| Request | Who | What |
|---|---|---|
| `POST /claims` | U | ask for food |
| `GET /claims` | U | what I collect, or what is collected from me |
| `GET /claims/{claim_id}` | E | one claim; for the receiver with everything to show at the door |
| `POST /claims/{claim_id}/accept` | G | |
| `POST /claims/{claim_id}/decline` | G | |
| `POST /claims/{claim_id}/cancel` | E | |
| `POST /claims/{claim_id}/share-phone` | E | show my number to the other side |
| `POST /claims/{claim_id}/giver-absent` | R | nobody opened the door |
| `POST /claims/{claim_id}/presence` | R | the open screen reports every 4 seconds |
| `POST /claims/{claim_id}/tiles` | G | nine numbers to tap one of |
| `POST /claims/{claim_id}/handover` | E | finish, with one of the five proofs |
| `POST /claims/{claim_id}/confirm` | E | agree or disagree with "it was handed over" |
| `POST /claims/{claim_id}/report` | E | illness, smell, wrong person and others |
| `POST /handovers/sync` | U | handovers finished without a network |

## Messages

| Request | Who | What |
|---|---|---|
| `POST /conversations` | U | open, or find the one that exists |
| `GET /conversations` | U | mine |
| `GET /conversations/{conversation_id}/messages` | E | newest first, or everything after one |
| `POST /conversations/{conversation_id}/messages` | E | send |
| `POST /conversations/{conversation_id}/read` | E | seen |

## Administration

| Request | Who | What |
|---|---|---|
| `GET /admin/overview` | A | numbers of today |
| `GET /admin/search` | A | record number, phone, name or id |
| `GET /admin/trace` | A | who gave what to whom, with the check of the chain |
| `GET /admin/reports` | A | |
| `PATCH /admin/reports/{report_id}` | A | |
| `GET /admin/listings` | A | |
| `POST /admin/listings/{listing_id}/{action}` | A | `freeze`, `unfreeze`, `hide`, `unhide` |
| `POST /admin/listings/{listing_id}/notify-takers` | A | warn everybody who took from it, or give the all-clear |
| `GET /admin/providers` | A | businesses (without homes) |
| `GET /admin/providers/{provider_id}` | A | one, homes included |
| `POST /admin/providers/{provider_id}/suspend` | A | |
| `GET /admin/users` | A | |
| `GET /admin/users/{user_id}` | A | |
| `POST /admin/users/{user_id}/suspend` | A | |
| `GET /admin/jobs` | A | messages that wait or failed for good |
| `POST /admin/jobs/{job_id}/retry` | A | |
| `GET /admin/audit` | A | who read or did what in here |

## Health

`GET /health/live` and `GET /health/ready`, with and without `/api/v1`. Ready is 503
without a database. It also shows when the worker was last seen, how many messages failed
for good and how long the oldest one waits.
