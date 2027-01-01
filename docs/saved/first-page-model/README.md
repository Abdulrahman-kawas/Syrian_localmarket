# Model of a new first page (1 January 2027)

A page of its own, for the owner to look at and decide. The website does not use it, and nothing in `website/` was changed for it.

To see it, serve the whole repository, because the model borrows the website's colours, letters, photographs and ornament:

```sh
python3 -m http.server 8126
```

Then open `http://localhost:8126/docs/saved/first-page-model/`.

Nothing here talks to a server. The offers are samples, «قريب مني» answers with an example in Damascus, and a link that would leave the page says where it leads.

## What is different from the first page of today

- One sentence says what Lamma is, and it stays; the headline no longer changes by itself. The wheat is still the first picture.
- One main button, «شوف العروض», on the phone too, and beside it «قريب مني».
- The story in four photographs takes the place of the five changing pictures: a seller with burghul, a home with more than it needs, somebody who wants burghul or lentils, and what is past its date.
- One way to the offers and one way to offer something. Taken out: «كل العروض», the two buttons of the map, the form with the photograph, the list of governorates at the foot.
- Complaints, ideas and the three networks stand at the very end.
- The ten sights at the end are as they were.

## Lighter movement

`light.js` gives the same ornament and the same wandering light, but the page's own colour lies on top as a finished tile (`veil-day.svg`, `veil-night.svg`) with the lines cut out of it. Nothing has to be masked anew for every picture on the screen. The edges of the photographs are faded the same way, with colour on top. The same can be done on the page for signing in, where the film of wheat stutters.

## Before it goes live

- `story/` holds copies out of [the six ideas for the first picture](../first-picture-ideas/README.md), all from Flickr under CC BY 2.0. As there, the photographers are named together; each photograph has to be matched with its own photographer first.
- The story speaks of burghul and lentils, and no photograph shows them yet.
- `map-day.webp` and `map-night.webp` are still pictures of the map, only for the model.
