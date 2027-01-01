# Website

Five pages, Arabic and English, no framework and nothing to install.

| Page | What it is |
|---|---|
| `index.html` `site.js` | the front page: one sentence that says what Lamma is, one main button and "near me", the story in four pictures, offers and a live street map of the chosen governorate, how it works, for sellers, and writing to us at the very end |
| `offers.html` `offers.css` `market/` | all offers beside the street map, see below |
| `how.html` `how.js` | in detail: the handover on two phones side by side, a short film that plays by itself (the buyer's and the seller's, at the same moment, by number or by barcode), the way of the feed from a restaurant, a hotel and a factory to a farm, goods of factories |
| `account.html` | signing in, signing up the first time (`#new`), and for whoever is in their own page: details, pickups, offers, shops, signing out, deleting the account |
| `photos.html` | who took each photograph, and its licence. A new photograph needs its line there |

| Shared | |
|---|---|
| `style.css` | the look: two sets of colours (day, night), two corner sizes, one card, one button in two forms |
| `strings.js` | the sentences of `index.html` and `how.html` in both languages, and the governorates |
| `front.css` | the look of `index.html` alone, from the sky at the top to the ground at the bottom |
| `react.js` | how a page answers to the mouse (barely) and to a press, and the button for day and night |
| `intro.js` | the name written by hand in the middle, then the page opens: once a visit on the first page, and on every page that takes longer than 0.7 seconds |
| `story/` | the wheat of the first screen, and the pictures of the story: a stall, eggs in two hands, vegetables from the field (the sheep are in `photo/`), all CC BY 2.0. Their words are in `strings.js` (`people`). Only the wheat is loaded with the page. The film of wheat behind signing in is here, too |
| `sight/` | ten sights of Syria, their sky taken out; they stand together on one line above the foot of the page (CC BY and CC BY-SA). Earlier first screens are kept in `docs/saved/` |
| `photo/` | photographs of food, 1000 px and a square of 480 px (`_s`) (CC BY 2.0, found through Open Images) |
| `streets/` | the streets of the 14 cities as small packs, 18 MB in 136 files of which a visitor loads one to four. They are used when the map server cannot be reached. `tools/streets.py` makes them anew |
| `vendor/` | the map engine MapLibre GL JS (BSD) and a QR code maker (MIT), as delivered by their makers |
| `3d/` | no longer on the pages: the food models as formulas (C++) and Syria as 14 blocks, in the way of the [Saql engine](https://github.com/Pythonation/saql-3d-stores), whose header and MIT licence are in `3d/saql/` |

## The offers page

| File in `market/` | What it does |
|---|---|
| `config.js` | `API`: address of the server. Empty: the page plays with samples kept in the browser (`demo.js`) and says so at the top. `APP`: address of the app |
| `page.js` | list and map, one offer, reserving with pickup or delivery, writing to the seller, "my pickups" with the live number, "my offers" with the requests and the handover |
| `door.js` | signing in and signing up, in the dialog of the offers page and on `account.html`: a button for Google ("soon" until the server has its number) and one for e-mail, which remembers the last address. The e-mail has a code and a button that leads back here (`account.html#go=…`) |
| `live.js` `talk.js` | the open line to the server, for messages and notices; and the chat: a conversation with "is writing", "read", "online", messages that wait for the network, and the switch that closes the chat |
| `notices.js` | the bell: every notice in words, and the way there (`offers.html#news`) |
| `alerts.js` | "Tell me": the button beside the name of a shop, and the page with the chosen shops, the point on the map and the greatest distance (`offers.html#alerts`) |
| `ask.js` `help.js` | "Ask Lamma" (`offers.html#help`): a sentence becomes filters of the list or one of our answers; locked and marked "soon" until the server has a key. `help.js` holds the questions and answers in both languages, open to everybody. The server knows them by the same names (`backend/app/services/asks.py`, kept equal by a test) |
| `account.js` | the page `account.html` |
| `ornament.js` | the ornament behind the first page and behind signing in: its lines are drawn when the page opens, then a soft light wanders behind them. In its light form (`cut`, first page) the colour of the page lies on the light as a finished tile, `img/veil-day.svg` and `img/veil-night.svg`, whose colour has to be the same as `--sky` in `style.css` |
| `wheat.js` | the field of wheat behind signing in and signing up, a real film (`story/field.mp4`, 0.9 MB; `field-small.mp4`, 0.4 MB, for phones), silent: 30 pictures a second, two copies that melt into one another, started once all of it is here. No mask and no filter lies on it, only still sheets above it (`account.css`): with them a weak device drew 15 pictures a second instead of 30. With "reduce motion" or data saving only its first picture |
| `sell.js` | "Offer a product": **the giver's own photograph and own name for it**, price, expiry date, from which day to which day, where it is, pickup or delivery, with a card that shows what people will see. What is typed is kept while somebody signs in or adds their shop in between. "Write it from the picture" is locked and says "soon" until the server has a key (`features.ai` in `/config`) |
| `paid.js` | "Paid for somebody else": asking a verified shop, its price and its accounts, "I have paid", "it arrived", and the gift that goes up then. No money passes through the site |
| `line.js` | the line for what somebody else has reserved: taking a place, my number, "it is your turn"; for the giver who reserved and who waits, with a way to write to each |
| `ship.js` | Shipping with a company: which ones the seller works with, which one the customer picks and to where, and who has it now. Locked and marked "soon" until the server says `features.shipping`; the samples never say so |
| `shop.js` | "Add your shop": the map moves under a pin, the streets under it become buttons |
| `spot.js` | The streets and the quarter under a pin, for `shop.js` and `sell.js`, and the field that looks for a place on the map |
| `units.js` | Kilo, litre, bundle, box: the names and how they are counted in both languages |
| `keep.js` | Somebody else hands it over: the link for the giver to send, and the page it opens (`offers.html#keep=LINK`), without an account |
| `bills.js` | "My invoices": what I bought and sold, the PDF in both languages, who took it out and when, whose name is on it, the numbers of a shop; and the check of a sheet (`offers.html#receipt=CODE`), without an account. The two sample sheets in `sample/` are made by `tools/invoice.py` |
| `map.js` `syria.js` | the street map: open data (OpenStreetMap through OpenFreeMap) in our own drawing, light and dark. From far away the governorates with the number of their offers |
| `ui.js` | what all pages share: a card, a price, a date, a distance, and making a photograph smaller in the browser (which also takes out where it was taken) |
| `api.js` | session, renewal, one request per reservation (`Idempotency-Key`). Shares the session with the app's web version on the same address |
| `proof.js` | the number and the QR code, byte for byte as in `docs/CONTRACT.md` section 8 |
| `words.js` | every sentence in both languages |

A visitor sees what there is, where roughly, by how much it is reduced, and its expiry date. Price, place, giver and reserving come after signing in.

## Work on it

See it: `python3 -m http.server 8090` in this folder, then http://localhost:8090.

**Two looks.** Day: white and a quiet light green. Night: deep green. On the first screen the wheat melts into the background: the colour of the page runs over its edges. The sentence beside it stays. The ornament is drawn line by line when the page opens; then a soft golden and green light wanders behind it. It ends before the picture, so that nothing moves over it. Everywhere else photographs, words and the map lead. No glass, no shine; the mouse changes next to nothing. Everybody begins with the day look, whatever their device says, until they press the button; both are sets of variables at the top of `style.css`. The state's own emblem is not used, so that nobody takes the site for an official one.

Without WebGL 2 the page says that the map cannot be shown. With "reduce motion" nothing moves by itself.

**Near me.** The browser asks for the place only after the press. A visitor gets the offers of that governorate and stands on the street map; somebody who is signed in gets the nearest offers first, with price and distance. Whoever refuses picks the governorate.

**Samples:** the shops, prices and numbers of handovers are samples and the page says so. They come from the API once it is online.

**WhatsApp, Instagram, Facebook.** Put their addresses in `market/config.js` (`SOCIAL`). Until then the first page shows them as "soon". Complaints and ideas written there go to the server (`POST /complaints`) and stand in the admin web under reports.
