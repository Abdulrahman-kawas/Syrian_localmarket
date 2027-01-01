# Screens

What exists now, screen by screen. How it looks belongs to the look (see [MOBILE.md](MOBILE.md)); this page is about what a screen is for and what it does when something goes wrong.

Rules for all of them: usable at 360 px and with the largest text size, no colour as the only sign, touch areas of 48 px or more, nothing scrolls sideways, one main button per screen, no dead buttons. Every list has a loading, an empty, an offline and an error state with a way on.

## Mobile

### Tabs

| Screen | File | What it does |
|---|---|---|
| Near | `(tabs)/index` | the governorate's own front, offers near me first (visitors: what there is, without price or place, and all 14 governorates with their numbers); everything / free / reduced; farther ones under their own heading; last saved list when offline |
| Appointments | `(tabs)/dates` | open and finished, what I give and what I collect; how many handovers still wait for the network |
| I have food | `(tabs)/give` | my offers, live and old; the way to post |
| Messages | `(tabs)/messages` | one line per conversation |
| Me | `(tabs)/me` | counts, notices, my shops, language, theme, digits, governorate, sign out |

### Finding

| Screen | File | What it does |
|---|---|---|
| Governorate | `place` | all 14, or near me |
| Search and map | `search` | words, kind of food, verified only, order; list or map. A verified shop carries its mark on its own pin |
| Offer | `listing/[id]` | visitors: what it is, the area and until when, and the way in; or that it is over. Members: price, time left, who gives with the trust line, place, quantity, what it contains, expiry in words, safety line, reserve |
| Shop | `provider/[id]` | trust line, last deal, address, phone if shown, live offers. Its own people also see how it stands with verification |
| Not supported | `unsupported` | names the country that was found; browsing Syria stays open |

### Collecting

| Screen | File | What it does |
|---|---|---|
| Appointment | `claim/[id]` | what now: waiting, reserved, finished, ended. The trust line of the other side; a giver who decides also sees missed pickups of the last 90 days, never a number of free meals. Address and phone only after agreement. Backup number for paper |
| My number | `claim/[id]/show` | the live number with its picture, and the square. Works offline |
| Hand over | `claim/[id]/finish` | four ways: press one of nine numbers, scan, type, no phone. Offline it opens on typing |
| Receipt | on `claim/[id]` | from and to as two pieces, how it was proved and how strongly, record number |

A statement without a number is always possible, always marked as weak, and always confirmed by the other side.

### Giving

| Screen | File | What it does |
|---|---|---|
| Post | `post` | free or reduced, from home or a shop; every fault named next to its field; the draft survives closing the app. While the name is typed, fixed products are suggested, offline from the last list; free text always goes. A shop past its date sees why posting is stopped instead of the form |
| My offer | `offer/[id]` | who asked, stock, one hour more, pause, withdraw |
| Pick a place | `pick-place` | a point on the map |
| Shop: new, edit, staff | `provider/new`, `provider/[id]/edit`, `provider/[id]/staff` | staff are added by e-mail or phone and hand over from their own accounts, so the record names them |
| Verify the shop | `provider/[id]/verify` | why, days left or stopped, the last refusal with its reason; a picture of the front or the sign, register number and note optional, and a line not to photograph papers |

### The rest

`auth/sign-in` (one screen: the e-mail address or Google, then the code, then the names the first time only), `account` (name, alias, phone number, delete with a code from the mail), `+not-found` (an old or broken link), `verify` (a person asks to be checked, optional, no pictures), `stored` (what is stored and why), `notices`, `blocks`, `chat/[id]`, `report`. `gallery` exists only in test builds.

Every page for members can be opened from a link while signed out: it says why it needs an account, and leads back to itself after the sign-in.

### The trust line

A filled mark with a tick and "verified"; a weaker, outlined one with a telephone and "phone confirmed"; then "12 deals with 9 people", or "new" in the same quiet ink. On a card only the first mark and the number of deals; nothing at all when there are none. `Trust.badge` is not shown apart from this: the numbers say it.

## Admin web

| Page | Path | What it does |
|---|---|---|
| Overview | `/` | what waits for a person (reports, disputes, requests to be verified), numbers of the day, worker state |
| Search | `/search` | record number, phone, name or e-mail |
| Trace | `/trace/...` | who gave, who took, who handed over for whom, how it was proved, failed tries, everybody else who took from the same offer, chain intact or broken; freeze, warn, all clear. An alias stands beside the real name, here and everywhere else |
| Verification requests | `/checks` | whoever waits longest first, with the pictures; approve, or refuse with a reason that is sent as written |
| Offers, people, shops | `/offers`, `/people`, `/providers` | search, open, suspend or take a mark away with a reason |
| Product names | `/names` | what people typed, most used first. By keyboard: arrows move, 1 to 3 link to a similar product, N makes one, L finds one, I ignores; by the place of the key, so an Arabic keyboard works too. A row leaves at once and comes back if the server refuses. The last two tabs are the fixed list itself and the products that are no longer suggested, which can be brought back |
| Market data | `/market` | what sold, for how much, where, on which day and at which hour, and what was searched in vain; CSV of whole closed months |
| Reports | `/reports` | open, in review, closed |
| Jobs | `/jobs` | what the worker could not do; try again |
| Log | `/log` | every act of every admin, with its reason |

## How it was checked

56 screens and scroll positions against the real API, four times: English light and Arabic dark at 360 px, English dark and Arabic light at 412 px, each with the largest text size (1.3). The larger text is simulated in the browser; a script lists text that is cut or leaves the screen. The home screen in all 14 governorates, light and dark. Handover by all ways, online and offline, with two browsers. Real phones were not tried. Windows of 1280 and 1920 px: every tab, the offer, search, post and account, Arabic light and English dark.
