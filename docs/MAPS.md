# Maps

How the app shows where food is. Code: `mobile/src/map/`. Data: `GET /map`, `GET /coverage`, `GET /config` (see [CONTRACT.md](CONTRACT.md)).

> **Not seen yet:** real OpenFreeMap tiles. Their host is blocked where this was built, so every map picture so far uses test tiles in the same schema (OpenMapTiles). Look at Damascus, Aleppo and a village at zoom 6, 12 and 16, in both languages and both themes, before the first release.

## Two maps

| | Street map | Sketch |
|---|---|---|
| When | tiles arrive | no tiles, no network, or `MAP_PROVIDER=none` |
| Drawn by | MapLibre GL 6 | the app itself, with plain views |
| Shows | streets, places, pins, my position | pins around the middle, true to direction and distance, with a scale |
| Needs | the network and WebGL | only the saved or fresh list of places |

The change to the sketch is automatic: after 9 seconds without the engine or its tiles, or on an error. One button tries the street map again. The sketch is no error screen: a person can still see that the bakery is 400 m to the north and open it.

### The 14 governorates

Visitors get a third one that needs neither tiles nor engine: the outlines of the governorates with the number of offers in each (`SyriaMap.tsx`, 5 KB in the app). `scripts/build-syria.mjs` makes them from the backend's own boundary file (geoBoundaries, CC BY 4.0, named under the map). Damascus is drawn as a circle, because its real outline is too small for a finger. The same numbers stand as buttons below, so nobody has to hit a shape.

## Street map

- MapLibre runs inside a DOM component (`MapCanvas.tsx`): a web view on phones, a plain element on the web. No native map library and no key are needed.
- The engine is its own bundle and loads only when a map is opened. Its worker travels in the app as text (`scripts/map-worker.mjs` writes `worker.gen.ts` after every install), because there is no server inside the phone to load it from.
- The drawing is ours (`style.ts`), in the colours of the look, light and dark. Names come in the reader's language first, then in what the tiles have.
- No glyph server is asked. Letters are drawn with the app's own fonts, so Arabic joins correctly and works with any tile host.
- The line that names the makers of the map is always visible. OpenStreetMap requires it.

## Choosing the tiles

Only the server decides; the app reads `GET /config`.

| `MAP_PROVIDER` | Meaning |
|---|---|
| `openfreemap` (default) | free, no key, somebody else's server |
| `selfhosted` | our own TileJSON in `MAP_TILEJSON_URL`, for example a file of Syria behind our own cache |
| `maptiler` | paid, with a key restricted to our app |
| `none` | sketch only |

Tiles must be vector tiles in the OpenMapTiles schema. A change needs no new app version.

## Pins

- Up to a certain number of places the server sends places, above it clusters (`mode`). Places are shops (exact point) and home areas (never exact, no name).
- Pins that would cover each other on the screen become one pin with the sum (`group.ts`). It is worked out again at every quarter step of zoom, so they come apart on the way in. No offer is lost: a test checks that at five zoom levels.
- Colour is never the only sign: homes, shops, free food and sales differ in shape and in a word.
- A pin opens a panel with its offers. A pin of several places names how many places it holds. Lists of more than 50 say that more is in the list view.
- A verified shop has a small square with a tick on the corner of its own pin, on the map and on the sketch, and the word in its panel. A pin that several places share never carries it. "Verified only" asks the server for `verified=true`.
- Names of towns step aside for pins.

## Near me

- The position is asked for only when somebody presses "near me", or used quietly if it was allowed earlier. It is rounded to about ten metres on the phone, kept in memory only, and never stored.
- Refused: the app says so and offers the list of governorates. When the phone will not ask again, a button opens its settings.
- Outside Syria: a screen of its own says which country was found and that the app works in Syria only. "Browse Syria" stays open to everybody.
- Around you means 10 km. Farther offers follow under the heading "Farther than 10 km", so the list never ends early.

## Picking a place

`pick-place` moves the map under a fixed mark and saves the middle. It works on the street map; without one, "my place now" fills the point.

The website and the app ask `GET /geo/address` for what lies there and offer the names of the streets as buttons.

## Names of streets

The server knows them from its own table, so nobody else learns where a person stands. Fill it once, and again when there is newer data:

```sh
cd backend
python -m app.geo.streets ../website/streets          # the fourteen cities, nothing to download
python -m app.geo.streets syria-latest.osm.pbf        # the whole country, from Geofabrik; needs: pip install osmium
```

The street of every shop that is verified is learned as well. Without any import the website reads the names from the tiles of the map.

## Checks

`src/map/map.test.ts`: no two pins overlap and no offer is lost, grouping does not depend on the order of the answer, scale and direction of the sketch, requests that do not change with a trembling finger, names in both languages, no glyph address.
