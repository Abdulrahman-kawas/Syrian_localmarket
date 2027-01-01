<p align="center">
  <img src="docs/images/banner.webp" width="100%" alt="The citadel of Aleppo, the norias of Hama and the Hamidiyah souq of Damascus, joined by the lines of a Syrian ornament on deep green, beside the words: Good food for less, from shops near you">
</p>

<h1 align="center">Lamma · لمّة</h1>

<p align="center">
  A Syrian idea between people: a certain thing, from this date to this date, for less or as a gift.<br>
  Arabic and English, all 14 governorates, built for large numbers from the first day.
</p>

<p align="center">
  <img alt="Python 3.12" src="https://img.shields.io/badge/Python-3.12-1F4E96?style=flat-square">
  <img alt="FastAPI" src="https://img.shields.io/badge/API-FastAPI-0E6657?style=flat-square">
  <img alt="PostgreSQL 16 and PostGIS" src="https://img.shields.io/badge/PostgreSQL_16-PostGIS-0B5E8A?style=flat-square">
  <img alt="Expo, React Native" src="https://img.shields.io/badge/App-Expo-5D3D8F?style=flat-square">
  <img alt="React admin" src="https://img.shields.io/badge/Admin-React-A8351F?style=flat-square">
  <img alt="Arabic and English" src="https://img.shields.io/badge/Arabic-English-7D5600?style=flat-square">
</p>

<p align="center">
  <a href="#run-it">Run it</a> ·
  <a href="#how-a-handover-is-proved">Handover</a> ·
  <a href="#how-it-is-built">Architecture</a> ·
  <a href="#what-works-today">Status</a> ·
  <a href="#documents">Documents</a> ·
  <a href="README.ar.md">بالعربي</a>
</p>

---

Trader and neighbour alike, we all need each other. **When a product comes close to its expiry date, its price goes down here**, or it becomes a gift, and it reaches somebody while it is good. The seller gets part of the cost back and decides from which date to which date. A single loaf is as welcome as a whole carton. It helps people, it helps sellers, it lets people help one another, and it means less waste and smaller losses for traders, factories and farms.

- **Reduced or at cost.** Shops, bakeries, restaurants, factories and warehouses sell food that is close to its date, at least 10 % below its usual price. Every offer shows its expiry date, the old price and the new one.
- **Sakbeh.** A plate for the neighbours, an old Syrian habit. Anybody, homes included, gives food as a gift. One portion goes to exactly one person.
- **Reserved, or brought to the door.** Whoever sees an offer writes to the seller, reserves it, or has it brought to their address if the seller delivers. Payment is by hand, outside the app.
- **For animals.** What is no longer for people becomes feed. It comes from restaurants, hotels and factories, where there is enough of it in one place to be worth the trip.
- **A record for every handover.** Who gave, who took, what, when, and how we know. Nobody can change or delete it afterwards.

## The app

<img src="docs/images/app-browse.webp" width="100%" alt="Three phone screens: offers near you in English, the same list in Arabic, and one offer with price, pickup time and the reserve button">

Offers nearest to you come first, with the distance, the reduction and the time left. The whole app turns around for Arabic, and there is a light and a dark theme.

## How a handover is proved

<img src="docs/images/app-handover.webp" width="100%" alt="The receiver's phone shows the number 1357 and a QR code; the giver picks 1357 among nine pictures; the receipt says who gave to whom">

The receiver shows, the giver finishes. There are several ways, so that nobody is stuck because a camera is broken or a battery is empty:

| Way | What happens | Strength |
|---|---|---|
| QR code | the giver scans the receiver's screen | 3 of 3 |
| Live number, typed | the receiver's screen shows 4 digits that change every minute; the giver types them | 3 of 3 |
| Live number, pressed | the giver presses the right one of nine numbers with pictures, no typing or reading needed | 2 of 3 |
| Backup number | 6 digits that also work on paper, or for somebody who collects for you | 2 of 3 |
| Both agree | one side says it was handed over, the other confirms | 1, then 2 |

QR code and typed numbers also work while the giver has no connection; the phone sends them when it is back online.

<img src="docs/images/admin-record.webp" width="100%" alt="The admin web shows one handover record: from Layla to Samia, number tapped, strength 2 of 3, and the note that the chain is intact">

The administrators find any handover by its number, a name or a phone number. Every line of the record carries the fingerprint of the line before it, so a change would show.

## Every governorate has its own face

<img src="docs/images/governorates.webp" width="100%" alt="Fourteen tiles, one per governorate, each with its own colour and pattern: damask for Damascus, laurel soap for Aleppo, the noria for Hama and so on">

Colour means place. Damascus has damask, Aleppo its stacked laurel soap, Hama the noria, Latakia the letters of Ugarit. The app, the website and the map take on the look of wherever you are.

## The website

<img src="docs/images/website.webp" width="100%" alt="The front page, the form where a giver adds their own photograph and price, the offers page with the streets of Damascus and prices on them, and two phones in Arabic with the map by night and the front page">

The first page says what Lamma is for and shows what is on offer around you, on a street map that also works when the map server does not. Anybody can offer something: **their own photograph, their own name for it**, the price, the expiry date, from which day to which day, and whether people pick it up or have it brought to them. A shop puts itself on the map street by street.

Anybody can look. Price, place and reserving come after signing in with one press (Google) or a code by e-mail. There is a look for the day and one for the night. Every photograph carries [the name of who took it](website/photos.html).

## Run it

You need [Docker](https://docs.docker.com/get-docker/) and [Node.js](https://nodejs.org) 22 or newer. No key and no account with any service.

```bash
# 1. API, worker, database and admin web
docker compose up --build --wait
docker compose exec api python -m app.db.demo     # examples in all 14 governorates

# 2. the app, in a browser
cd mobile
npm ci
npm run web
```

| What | Where |
|---|---|
| App | http://localhost:8081 |
| Admin web | http://localhost:5173 |
| API | http://localhost:8000/docs |
| Website | `python3 -m http.server 8090 -d website`, then http://localhost:8090 |

<details>
<summary><b>Accounts for trying it</b></summary>

The password is `demo12345` for all but the administrator.

| Phone | Who |
|---|---|
| `0900000001` | Layla, shares meals in Damascus |
| `0900000002` | Samia, has claimed one of them |
| `0900000003` | Abd al-Rahman, a bakery in Aleppo |
| `0900000004` | Yusuf, works in that bakery |
| `0900000005` | Samer, a factory near Damascus |
| `0900000000` | the administrator, password `admin12345` |

To see a handover, open the app as Samia in one browser and as Layla in another. Example offers end after some hours; the demo command fills them up again.

These passwords are public, so this is for trying only. For real use see [OPERATIONS.md](docs/OPERATIONS.md).
</details>

<details>
<summary><b>On a phone, other ports, stopping, logs</b></summary>

On a phone in the same network, with your computer's address:

```bash
EXPO_PUBLIC_API_URL=http://192.168.1.20:8000/api/v1 npx expo start
```

| To | Type |
|---|---|
| stop | `docker compose down` |
| stop and forget all data | `docker compose down -v` |
| use other ports | `DB_PORT=5433 API_PORT=8001 ADMIN_PORT=5174 VITE_API_URL=http://localhost:8001/api/v1 docker compose up --build --wait` |
| and tell the app about them | `EXPO_PUBLIC_API_URL=http://localhost:8001/api/v1 npm run web` |
| see what happens | `docker compose logs -f api worker` |
| change a setting or add a key | `cp .env.example .env` and edit it; every key is explained there, free and paid |
</details>

<details>
<summary><b>Working on the code</b></summary>

The backend without Docker needs Python 3.12, and PostgreSQL 16 with PostGIS and `btree_gist` (`docker compose up -d db` will do).

```bash
cd backend
python3.12 -m venv .venv && . .venv/bin/activate
pip install --require-hashes -r requirements-dev.lock
alembic upgrade head
uvicorn app.main:app --reload          # and in a second window: python -m app.worker
```

The checks, which CI runs as well:

```bash
# backend/   needs PostgreSQL, and redis-server on the PATH (or TEST_REDIS_URL)
ruff check . && black --check . && mypy . && python -m tests.parallel

# mobile/ and admin-web/
npm run lint && npm run typecheck && npm test
```

`python -m tests.parallel` makes its own databases next to `TEST_DATABASE_URL` (`localmarket_test` on this computer when it is not set) and empties them. The role needs the right to create databases and extensions, as the one in the `db` service has.
</details>

## How it is built

```mermaid
flowchart LR
    M["App<br/>Expo, React Native"] --> API
    S["Website<br/>plain web, map in 3D"] --> API
    W["Admin web<br/>React"] --> API
    API["API<br/>FastAPI, any number of copies"] --> PG[("PostgreSQL 16<br/>+ PostGIS")]
    API --> ST["Pictures<br/>disk, S3 or Azure Blob"]
    WK["Worker<br/>deadlines, messages, counts"] --> PG
    WK --> N["E-mail, WhatsApp, push"]
    M --> T["Map<br/>MapLibre, OpenFreeMap"]
```

- **One portion, one person** is held by a unique index in the database, so two people who press at the same moment cannot both get it.
- **One database is the whole truth.** Offers, claims, records and background jobs live in PostgreSQL. No queue or cache can disagree with it.
- **Every outside service is optional** and chosen by one line in [`.env.example`](.env.example). Without any of them the system still runs.

| Measured with 300,000 live offers | |
|---|---|
| Requests answered | 316 to 334 a second, 32 clients that never pause |
| 95 of 100 answers | within 232 ms |
| Machine | 4 processors, shared by clients, API and database |

How this was measured, and what it does not show: [PERFORMANCE.md](docs/PERFORMANCE.md).

## What works today

| | |
|---|---|
| ✅ Built and tested | offers, map, claims, all five handover proofs also offline, the record, chat, notices, reports, admin web, public website with offers, a street map, own photographs, delivery and messages to the seller |
| 🔨 Being built now | trust marks and verified shops, aliases, a fixed list of products, market figures without personal data; signing in with Google or an e-mail code in the app |
| 📋 Decided, next | offers without counting, a reminder before the expiry date, factory lots, animal feed and its collectors, rules for meat, fish and chilled food, medicines through pharmacies (switched off at first) |
| ⚠️ Not tried yet | real phones, the Google button with a real client ID, the camera on a device, push messages, a public server |

## Design

The app wears its first design. Four more were drawn for the same screens, and the final choice is open: [see and press all five](docs/design/options/README.md).

<img src="docs/images/design-options.webp" width="100%" alt="The home screen in five designs: Ablaq, Sahn, Hara, Souk and Sufra">

## Where things are

```
backend/      API and worker
mobile/       the app
admin-web/    the administrators' website
website/      the public website, its photographs and the streets of 14 cities
infra/        the backend on Azure, described with Bicep
deploy/trial/ everything in one container, for trying it with a few friends (steps in Arabic)
docs/         documents
```

[PROJECT_MAP.md](PROJECT_MAP.md) goes one level deeper.

## Documents

| | |
|---|---|
| [PLAN.md](docs/PLAN.md) | what the product is and why (Arabic) |
| [CONTRACT.md](docs/CONTRACT.md) | every rule, number, field and error; binding for all parts |
| [ARCHITECTURE.md](docs/ARCHITECTURE.md) · [DATA_MODEL.md](docs/DATA_MODEL.md) · [API.md](docs/API.md) | how it is built |
| [SCREENS.md](docs/SCREENS.md) · [MOBILE.md](docs/MOBILE.md) · [MAPS.md](docs/MAPS.md) | the app, screen by screen |
| [SECURITY.md](docs/SECURITY.md) · [OPERATIONS.md](docs/OPERATIONS.md) · [PERFORMANCE.md](docs/PERFORMANCE.md) | protecting, running and measuring it |
| [HANDOFF.md](docs/HANDOFF.md) | how another person or AI takes over |

## About the name

*Lamma* (لمّة) is people coming together. It has one wordmark for each language: in Arabic two eight-pointed stars are its dots, and in English the Arabic sign for a double letter sits above the double m. To change the name: `APP_NAME_AR` and `APP_NAME_EN` in `.env`, [`mobile/src/brand.json`](mobile/src/brand.json), `name` and `title` in [`website/strings.js`](website/strings.js) and [`website/market/words.js`](website/market/words.js), and the head of [`website/index.html`](website/index.html) and [`website/offers.html`](website/offers.html), which also hold the wordmark (`#mark-ar`, `#mark-la`).
