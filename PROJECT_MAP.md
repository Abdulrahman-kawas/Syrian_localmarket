# Project map

Where things are. Whoever adds, moves or removes a folder updates this page in the same
change.

```
backend/          API and worker (Python, FastAPI, PostgreSQL)
mobile/           the app (Expo, React Native; also runs in a browser)
admin-web/        the administrators' website (React, Vite)
website/          the public website with live 3D models (no framework; its README explains it)
infra/            the backend on Azure, described with Bicep (compiled, never deployed)
docs/             documents
.github/          checks that run on every change
docker-compose.yml   the whole system on one computer
.env.example         every setting, explained
```

## backend/

```
app/
  main.py           puts the API together
  worker.py         background work: python -m app.worker
  keys.py           prints new secrets: python -m app.keys
  make_admin.py     the first administrator: python -m app.make_admin ADDRESS
  reference.py      the fixed lists: categories, governorates, states
  api/              routes: one file per section of the contract
  schemas/          shapes of requests and answers
  services/         all rules
    lifecycle.py      states of claims and offers, stock, timers
    claims.py         asking, accepting, cancelling, reporting
    handover.py       the five proofs, online and offline
    custody.py        the record that cannot be changed
    trace.py          reading that record
    feed.py  map.py   what is near me
    cards.py          how an offer looks to somebody; hides homes
    teasers.py        what a visitor sees
    sign_in.py        Google and codes by e-mail
    trust.py  alias.py  verification.py  checks.py   badge, shown name, being checked
    products.py       the list of products and what people call them
    market.py  insights.py  searches.py   market data, and what of it may leave the house
    listings.py  providers.py  accounts.py  messages.py  notices.py
    blocks.py  reports.py  admin.py  media.py
    jobs.py  texts.py   messages to the outside world, and their words
  models/           tables
  core/             settings, clock, tokens, Google's tokens, proof numbers, limits,
                    Arabic text, errors
  geo/              outlines of governorates and countries, towns
  media/            cleaning and shrinking pictures
  providers/        outside services: e-mail, WhatsApp, push, storage
  db/               database session, demo data (python -m app.db.demo)
alembic/versions/   changes of the database, in order
loadtest/           fill a database, measure the speed
tests/              one file per subject; python -m tests.parallel runs them all
requirements*.lock  exact versions, made from pyproject.toml
```

## mobile/

```
src/app/          screens; a file is an address
src/components/   building blocks
src/looks/        design options
src/theme/        colours, sizes, the character of each governorate
src/map/          the map, its style, and the sketch without a network
src/state/        what the phone remembers: session, language, waiting handovers
src/api/          talking to the API
src/i18n/         all words, Arabic and English
src/lib/          small tools, among them the proof numbers
assets/  design/  pictures, and the program that draws them
```

## admin-web/

```
src/pages/        overview, search, trace, reports, offers, givers, people, messages, log
src/ui/           building blocks
src/api/          talking to the API
src/i18n/         all words, Arabic and English
```

## docs/

[PLAN](docs/PLAN.md) · [CONTRACT](docs/CONTRACT.md) ·
[ARCHITECTURE](docs/ARCHITECTURE.md) · [DATA_MODEL](docs/DATA_MODEL.md) ·
[API](docs/API.md) · [SECURITY](docs/SECURITY.md) · [OPERATIONS](docs/OPERATIONS.md) ·
[PERFORMANCE](docs/PERFORMANCE.md)

`docs/design/` holds the design options, `docs/debate/` how the plan came about,
`docs/contract/` the test numbers shared by backend and app, `docs/archive/` documents of
the first version, which no longer describe the code.

## Where to change what

| To change | Look at |
|---|---|
| the name of the app | `APP_NAME_AR` and `APP_NAME_EN`, and `mobile/src/brand.json` |
| a rule or a time limit | the contract first, then the constants at the top of `backend/app/services/` |
| a kind of food | `backend/app/reference.py`; it needs a migration for the check in the database, and pictures in the app |
| who gets in and how | `backend/app/services/sign_in.py`, `GOOGLE_CLIENT_IDS`, `PASSWORD_SIGN_IN` |
| what visitors see | `backend/app/services/teasers.py`, and the list of open routes in `tests/test_visitors.py` |
| what may be exported | `backend/app/services/insights.py` |
| a table | `backend/app/models/`, then `alembic revision` |
| an outside service | `backend/app/providers/`, and its keys in `core/config.py` and `.env.example` |
| words | `src/i18n/` in the app and in the admin web, `services/texts.py` for messages |
| a town | `backend/app/geo/places.csv` |
