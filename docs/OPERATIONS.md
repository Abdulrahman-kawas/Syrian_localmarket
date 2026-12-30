# Operations

Running the system for real people. For trying it on one computer, the
[README](../README.md) is enough.

## What runs

| Part | Command | How many |
|---|---|---|
| Database | PostgreSQL 16 with `postgis` and `btree_gist` | 1, with backups |
| API | image `backend/`, command `api` | 1 or more |
| Worker | the same image, command `worker` | 1 is enough, more do no harm |
| Admin web | image `admin-web/`, static files on port 80 | 1 |
| Mobile app | built with Expo | |

`api` first brings the database to the newest version and then serves on port 8000. Copies
that start together wait for each other. To run migrations as their own step, use the
command `migrate`.

```bash
docker build -t forsa-backend backend
docker build -t forsa-admin --build-arg VITE_API_URL=https://api.example.com/api/v1 admin-web

docker run --rm forsa-backend python -m app.keys     # three secrets, keep them safe
docker run -d --env-file production.env -p 8000:8000 forsa-backend api
docker run -d --env-file production.env forsa-backend worker
```

The address of the API is built into the admin web and the mobile app
(`VITE_API_URL`, `EXPO_PUBLIC_API_URL`), so each needs a build per address.

`infra/` describes the same on Azure (Container Apps, PostgreSQL Flexible Server, Blob
Storage). It compiles without a warning, but **nobody has deployed it yet**.

## Settings

All of them are in [`.env.example`](../.env.example) with their price class. Production
does not start until these are right, and says which one is not:

| Setting | Value |
|---|---|
| `APP_ENV` | `production` (the image sets it) |
| `DATABASE_URL` | with a password of your own |
| `JWT_SECRET_KEY`, `PROOF_PEPPER`, `QR_SIGNING_KEY` | from `python -m app.keys` |
| `ALLOWED_HOSTS` | the host names of the API |
| `CORS_ORIGINS` | the address of the admin web |
| `EMAIL_PROVIDER` or `WHATSAPP_PROVIDER` | with its keys; without it nobody could sign up |

Also look at:

- `TRUSTED_PROXY_HOPS`: how many of your proxies stand before the API (1 in production).
  Too high lets strangers invent addresses, too low counts everybody as one.
- `STORAGE_PROVIDER`: `local` needs a volume at `/data` that all copies of the API share.
  With more than one server use `s3` or `azure`.
- `WEB_CONCURRENCY`: processes per container, one per processor. Each process may open
  `DB_POOL_SIZE + DB_MAX_OVERFLOW + 8` connections (28 by default); PostgreSQL allows 100
  unless told otherwise.
- `CUSTODY_CONTACT_DAYS`: after how many days phone and e-mail disappear from finished
  records. Empty keeps them. Names, times and proofs stay.

## The first administrator

Sign up in the app like everybody else, then once in the database:

```sql
UPDATE users SET role = 'admin' WHERE phone = '+963...' AND verified_at IS NOT NULL;
```

`python -m app.db.demo` makes an administrator with a public password and refuses to run in
production.

## Watching

`GET /health/ready`:

| Field | Meaning | Worry when |
|---|---|---|
| status 503, `db: false` | no database | at once |
| `worker_last_seen` | sign of life, every 10 s | older than 2 minutes: messages and notices are late |
| `jobs_dead` | messages given up after 8 tries | above 0: open "Stuck jobs" in the admin web, repair the cause, retry |
| `oldest_due_job_s` | how long the oldest message waits | above 60: the mail or WhatsApp service is slow |

`GET /health/live` only says that the process answers; use it for restarts.

Logs are JSON lines on standard output. Search for `"level": "ERROR"`:
`unhandled_exception` (a bug), `job_failed`, `claims_not_ended`, `duty_failed`,
`rate_store_unavailable`, `image_store_failed`.

## Backup and restore

Back up the database **and** the three secrets **and** the pictures. Without
`PROOF_PEPPER` and `QR_SIGNING_KEY` a restored database works, but the codes of open
claims change.

```bash
# save
docker compose exec -T db pg_dump -U localmarket -Fc localmarket > backup.dump

# bring back, into an empty database
docker compose exec -T db createdb -U localmarket restored
docker compose exec -T db pg_restore -U localmarket -d restored --exit-on-error < backup.dump
```

Then check that the record is whole:

```bash
docker compose exec -T -e DATABASE_URL=postgresql+psycopg2://localmarket:localmarket@db:5432/restored api python - <<'P'
from sqlalchemy import select
from app.db.session import SessionLocal
from app.models import CustodyEvent
from app.services.custody import chain_is_valid
with SessionLocal() as db:
    listings = db.scalars(select(CustodyEvent.listing_id).distinct()).all()
    broken = [str(i) for i in listings if not chain_is_valid(db, i)]
print(len(listings), "chains checked, broken:", broken or "none")
P
```

This was done once, on 28 December 2026, with the demo data on the compose stack: 189
listings, 7 claims, 206 custody events and 48 users came back in the same numbers, 189
chains were checked, none was broken, and the triggers that protect the record were in
place. A restore of a large database has not been timed.

For real operation use a service with point-in-time recovery, and try a restore before the
first day and then every few months.

## New versions

1. Back up.
2. Read what is new in `backend/alembic/versions`. An index is built while people wait to
   post or claim: 300,000 offers took 6 seconds. Anything that changes columns wants the
   old copies stopped first.
3. Start the new `api`, which runs the migrations, watch `/health/ready`, then replace the
   worker.

To go back, run `alembic downgrade <old revision>` with the **new** image and then start
the old one, or restore the backup. The move from the first version (`0004_marketplace`)
can only be undone with a backup.

## Large tables

- Autovacuum must stay on. The counts on the map read an index only, which works well as
  long as vacuum keeps up.
- Nothing is removed automatically from `listings`, `claims`, `messages`,
  `custody_events` and `audit`. Pictures that were uploaded and never used stay as well.
- Limits and signs for the next step are in [ARCHITECTURE.md](ARCHITECTURE.md), "Growing".

## When something is wrong

| What people see | Look at |
|---|---|
| "The code does not arrive" | `jobs_dead`, "Stuck jobs" in the admin web, the mail service |
| Somebody fell ill | nothing to switch: the offer is frozen already. In the admin web open the trace, then warn the others or give the all-clear |
| An offer must disappear now | admin web, `hide` or `freeze` |
| The map is grey, lists work | the tile service. `MAP_PROVIDER=none` shows lists and the sketch only |
| Everybody gets "too many requests" | `TRUSTED_PROXY_HOPS` is too low |

## Before going live

Open points that nobody could check from here:

- [ ] Codes really arrive: e-mail to Gmail, Outlook and local providers, WhatsApp to +963
      numbers. The sender's domain needs SPF, DKIM and DMARC.
- [ ] The tile service and the API can be reached from Syrian networks, mobile ones too.
- [ ] The limits per address fit. Mobile carriers put many people behind one address; the
      limits are 60 account requests in 10 minutes and 300 anonymous requests a minute per
      address. If people complain, raise `account_ip` and `_ANONYMOUS_PER_MINUTE` in
      `backend/app/core/rate_limit.py`.
- [ ] Every outside service once with real keys. So far SMTP, Azure Communication Services,
      Notification Hubs, Expo push, S3 and Azure Blob were only tested against stand-ins.
- [ ] The names of towns and countries, read by somebody from there.
- [ ] A restore from the real backup.
