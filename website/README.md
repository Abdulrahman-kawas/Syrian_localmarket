# Website

The public page: Arabic and English, no framework, nothing to install, no request to any other site.

| File | What it is |
|---|---|
| `index.html` `style.css` | the page and its look |
| `strings.js` | every sentence in both languages, the governorates, the foods with their days and prices, the sample offers |
| `site.js` | the food and its last days, "I have food", the collector's round, offers, handover, factories, languages. `APP` at the top is the address of the app; while it is empty the page shows no button for it |
| `scene.js` `things.js` | draws the models with WebGL 2, and puts them together |
| `models/` `img/food_*` | made by `3d/`, not by hand |
| `3d/` | the models as formulas (C++), in the way of the [Saql engine](https://github.com/Pythonation/saql-3d-stores), whose header and MIT licence are in `3d/saql/` |

See it: `python3 -m http.server 8090` in this folder, then http://localhost:8090.

Change a model: edit `3d/food.cpp`, then `python3 3d/build.py`. New still pictures: `node 3d/stills.cjs` (needs Playwright), then turn the PNG files into WebP. `models/shop.js` is used only for those pictures and is not kept.

Without WebGL 2 the page shows the still pictures. With "reduce motion" nothing moves by itself.

**Samples:** the shops, prices and numbers of handovers are samples and the page says so. They come from the API once it is online.
