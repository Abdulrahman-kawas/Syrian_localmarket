# Website

Two pages, Arabic and English, no framework and nothing to install: the front page (`index.html`) and the offers with the street map (`offers.html`). The front page asks no other site for anything. The offers page asks the map server for streets once a street map is opened, and Google for its button if a client ID is set on the server.

| File | What it is |
|---|---|
| `index.html` `style.css` | the page and its look |
| `strings.js` | every sentence in both languages, the governorates, the foods with their days and prices, the sample offers |
| `site.js` | the food and its last days, "I have food", the collector's round, offers, handover, factories, languages. `APP` at the top is the address of the app; while it is empty the page shows no button for it |
| `offers.html` `offers.css` `market/` | the offers page, see below |
| `glass.js` | the wall behind the page: an eight-fold ornament of fine slits with a light wandering behind them, and the window behind the food. Worked out by the graphics chip from a few lines, nothing to download. Very faint on purpose: words and food come first |
| `react.js` | how both pages answer to the mouse and to a press (light, lean, pull, the ornament that spreads from the pressed spot), and the button for day and night |
| `vendor/` | the map engine MapLibre GL JS (BSD) and a QR code maker (MIT), as delivered by their makers |
| `scene.js` `things.js` | draws the models with WebGL 2, and puts them together |
| `models/` `img/food_*` | made by `3d/`, not by hand |
| `3d/` | the models as formulas (C++), in the way of the [Saql engine](https://github.com/Pythonation/saql-3d-stores), whose header and MIT licence are in `3d/saql/` |

## The offers page

| File in `market/` | What it does |
|---|---|
| `config.js` | `API`: address of the server. Empty: the page plays with samples kept in the browser (`demo.js`) and says so at the top. `APP`: address of the app |
| `page.js` | list, filters, sign-in (Google button or a code by e-mail), offer, reserving, "my pickups" with the live number, picture and QR code |
| `syria3d.js` `syria.js` | Syria as 14 blocks, built in the browser from outlines of 5 KB. The more offers, the higher. Inlaid in greens, pearl and brass like the wood of Damascus. Without WebGL the same outlines are drawn flat |
| `map.js` | the street map: open data (OpenStreetMap through OpenFreeMap) in our own drawing, in the green of the site, light and dark, with raised buildings. The engine (1.5 MB before compression) is loaded only when a street map is opened |
| `shop.js` | "Add your shop": the map moves under a pin, the streets under it become buttons |
| `api.js` | session, renewal, one request per reservation (`Idempotency-Key`). Shares the session with the app's web version on the same address |
| `proof.js` | the number and the QR code, byte for byte as in `docs/CONTRACT.md` section 8 |
| `words.js` | every sentence in both languages |

A visitor sees what there is, where roughly, and until when. Price, place, giver and reserving come after signing in.

## Work on it

See it: `python3 -m http.server 8090` in this folder, then http://localhost:8090.

Change a model: edit `3d/food.cpp`, then `python3 3d/build.py`. New still pictures: `node 3d/stills.cjs` (needs Playwright), then turn the PNG files into WebP. `models/shop.js` is used only for those pictures and is not kept.

**Two looks.** Day: pearl, white, light green. Night: deep green, and the glass glows. The device decides until somebody presses the button; both are sets of variables at the top of `style.css`. The state's own emblem is not used, so that nobody takes the site for an official one.

Without WebGL 2 the page shows the still pictures and a still ornament. With "reduce motion" nothing moves by itself.

**Samples:** the shops, prices and numbers of handovers are samples and the page says so. They come from the API once it is online.
