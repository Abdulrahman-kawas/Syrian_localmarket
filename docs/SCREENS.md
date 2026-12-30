# Screens

What exists now, screen by screen. How it looks belongs to the look (see [MOBILE.md](MOBILE.md)); this page is about what a screen is for and what it does when something goes wrong.

Rules for all of them: usable at 360 px and with the largest text size, no colour as the only sign, touch areas of 48 px or more, nothing scrolls sideways, one main button per screen, no dead buttons. Every list has a loading, an empty, an offline and an error state with a way on.

## Mobile

### Tabs

| Screen | File | What it does |
|---|---|---|
| Near | `(tabs)/index` | the governorate's own front, offers near me first; everything / free / reduced; farther ones under their own heading; last saved list when offline |
| Appointments | `(tabs)/dates` | open and finished, what I give and what I collect; how many handovers still wait for the network |
| I have food | `(tabs)/give` | my offers, live and old; the way to post |
| Messages | `(tabs)/messages` | one line per conversation |
| Me | `(tabs)/me` | counts, notices, my shops, language, theme, digits, governorate, sign out |

### Finding

| Screen | File | What it does |
|---|---|---|
| Governorate | `place` | all 14, or near me |
| Search and map | `search` | words, kind of food, order; list or map |
| Offer | `listing/[id]` | price, time left, place, quantity, what it contains, expiry in words, safety line, reserve |
| Shop | `provider/[id]` | address, phone if shown, live offers |
| Not supported | `unsupported` | names the country that was found; browsing Syria stays open |

### Collecting

| Screen | File | What it does |
|---|---|---|
| Appointment | `claim/[id]` | what now: waiting, reserved, finished, ended. Address and phone only after agreement. Backup number for paper |
| My number | `claim/[id]/show` | the live number with its picture, and the square. Works offline |
| Hand over | `claim/[id]/finish` | four ways: press one of nine numbers, scan, type, no phone. Offline it opens on typing |
| Receipt | on `claim/[id]` | from and to as two pieces, how it was proved and how strongly, record number |

A statement without a number is always possible, always marked as weak, and always confirmed by the other side.

### Giving

| Screen | File | What it does |
|---|---|---|
| Post | `post` | free or reduced, from home or a shop; every fault named next to its field; the draft survives closing the app |
| My offer | `offer/[id]` | who asked, stock, one hour more, pause, withdraw |
| Pick a place | `pick-place` | a point on the map |
| Shop: new, edit, staff | `provider/new`, `provider/[id]/edit`, `provider/[id]/staff` | staff hand over from their own accounts, so the record names them |

### The rest

`auth/*` (sign in, sign up, code, forgotten password), `account`, `notices`, `blocks`, `chat/[id]`, `report`. `gallery` exists only in test builds.

## Admin web

| Page | Path | What it does |
|---|---|---|
| Overview | `/` | numbers of the day, worker state, open reports |
| Search | `/search` | record number, phone, name or e-mail |
| Trace | `/trace/...` | who gave, who took, who handed over for whom, how it was proved, failed tries, everybody else who took from the same offer, chain intact or broken; freeze, warn, all clear |
| Offers, people, shops | `/offers`, `/people`, `/providers` | search, open, suspend with a reason |
| Reports | `/reports` | open, in review, closed |
| Jobs | `/jobs` | what the worker could not do; try again |
| Log | `/log` | every act of every admin, with its reason |

## How it was checked

56 screens and scroll positions against the real API, four times: English light and Arabic dark at 360 px, English dark and Arabic light at 412 px, each with the largest text size (1.3). The larger text is simulated in the browser; a script lists text that is cut or leaves the screen. The home screen in all 14 governorates, light and dark. Handover by all ways, online and offline, with two browsers. Real phones were not tried.
