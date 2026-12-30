import type {
  ExpressionSpecification,
  LayerSpecification,
  LineLayerSpecification,
  StyleSpecification,
  SymbolLayerSpecification,
} from 'maplibre-gl';
import type { MapColors } from '@/looks/types';
import type { Language } from '@/state/preferences';

interface StyleInput {
  /** TileJSON address of vector tiles in the OpenMapTiles schema, or `null` for a bare ground. */
  tiles: string | null;
  colors: MapColors;
  language: Language;
  fonts: { regular: string; bold: string };
}

const nameIn = (language: Language): ExpressionSpecification =>
  language === 'ar'
    ? ['coalesce', ['get', 'name:ar'], ['get', 'name'], ['get', 'name:en']]
    : ['coalesce', ['get', 'name:en'], ['get', 'name:latin'], ['get', 'name']];

const width = (...stops: [zoom: number, px: number][]): ExpressionSpecification => [
  'interpolate',
  ['exponential', 1.5],
  ['zoom'],
  ...stops.flat(),
];

const inClass = (...names: string[]): ExpressionSpecification => ['in', ['get', 'class'], ['literal', names]];

/** Our own drawing of the street map, in the look's colours. There is no glyph server: letters come from the app's fonts. */
export function mapStyle({ tiles, colors: c, language, fonts }: StyleInput): StyleSpecification {
  const base: StyleSpecification = {
    version: 8,
    sources: {},
    layers: [{ id: 'land', type: 'background', paint: { 'background-color': c.land } }],
  };
  if (!tiles) return base;

  const from = (layer: string) => ({ source: 'base', 'source-layer': layer }) as const;
  const name = nameIn(language);
  const road = (
    id: string,
    classes: string[],
    widths: ExpressionSpecification,
    minzoom: number,
  ): LineLayerSpecification[] => {
    const shared = {
      type: 'line',
      ...from('transportation'),
      minzoom,
      filter: inClass(...classes),
      layout: { 'line-cap': 'round', 'line-join': 'round' },
    } as const;
    return [
      {
        ...shared,
        id: `${id}-edge`,
        paint: { 'line-color': c.edge, 'line-gap-width': widths, 'line-width': 1 },
      },
      { ...shared, id, paint: { 'line-color': c.road, 'line-width': widths } },
    ];
  };
  const roads = [
    road('street', ['minor', 'service'], width([12, 0.5], [15, 4], [18, 16]), 12),
    road('avenue', ['secondary', 'tertiary'], width([9, 0.5], [13, 3], [18, 22]), 9),
    road('highway', ['motorway', 'trunk', 'primary'], width([6, 0.7], [12, 3.5], [18, 28]), 6),
  ];

  const words = (size: ExpressionSpecification | number, bold = false) => ({
    'text-field': name,
    'text-font': [bold ? fonts.bold : fonts.regular],
    'text-size': size,
  });
  // A name that a pin would cover is written beside its place instead.
  const beside = {
    'text-variable-anchor': ['center', 'top', 'bottom', 'left', 'right'],
    'text-radial-offset': 0.8,
    'text-justify': 'auto',
  } satisfies SymbolLayerSpecification['layout'];
  const ink = (color: string) => ({
    'text-color': color,
    'text-halo-color': c.land,
    'text-halo-width': 1.5,
  });
  const labels: SymbolLayerSpecification[] = [
    {
      id: 'street-name',
      type: 'symbol',
      ...from('transportation_name'),
      minzoom: 14,
      layout: { ...words(12), 'symbol-placement': 'line' },
      paint: ink(c.labelSoft),
    },
    {
      id: 'landmark-name',
      type: 'symbol',
      ...from('poi'),
      minzoom: 15.5,
      filter: inClass('place_of_worship', 'hospital', 'pharmacy', 'school', 'college', 'park', 'bakery'),
      layout: { ...words(12), 'text-max-width': 8 },
      paint: ink(c.labelSoft),
    },
    {
      id: 'water-name',
      type: 'symbol',
      ...from('water_name'),
      layout: words(12),
      paint: { ...ink(c.labelSoft), 'text-halo-color': c.water },
    },
    {
      id: 'quarter-name',
      type: 'symbol',
      ...from('place'),
      minzoom: 11.5,
      filter: inClass('suburb', 'quarter', 'neighbourhood', 'hamlet'),
      layout: {
        ...words(['interpolate', ['linear'], ['zoom'], 11, 12, 16, 15]),
        ...beside,
        'text-max-width': 7,
      },
      paint: ink(c.labelSoft),
    },
    {
      id: 'town-name',
      type: 'symbol',
      ...from('place'),
      minzoom: 8,
      maxzoom: 15,
      filter: inClass('town', 'village'),
      layout: { ...words(['interpolate', ['linear'], ['zoom'], 8, 12, 14, 16]), ...beside },
      paint: ink(c.label),
    },
    {
      id: 'city-name',
      type: 'symbol',
      ...from('place'),
      maxzoom: 14,
      filter: inClass('city'),
      layout: { ...words(['interpolate', ['linear'], ['zoom'], 5, 13, 12, 22], true), ...beside },
      paint: ink(c.label),
    },
  ];

  const layers: LayerSpecification[] = [
    ...base.layers,
    {
      id: 'town',
      type: 'fill',
      ...from('landuse'),
      filter: inClass('residential', 'suburb', 'neighbourhood', 'commercial', 'industrial'),
      paint: { 'fill-color': c.town },
    },
    {
      id: 'green',
      type: 'fill',
      ...from('landcover'),
      filter: inClass('wood', 'grass', 'farmland'),
      paint: { 'fill-color': c.green, 'fill-opacity': 0.6 },
    },
    { id: 'park', type: 'fill', ...from('park'), paint: { 'fill-color': c.green } },
    { id: 'water', type: 'fill', ...from('water'), paint: { 'fill-color': c.water } },
    {
      id: 'river',
      type: 'line',
      ...from('waterway'),
      paint: { 'line-color': c.water, 'line-width': width([8, 0.8], [14, 3], [18, 10]) },
    },
    {
      id: 'building',
      type: 'fill',
      ...from('building'),
      minzoom: 15,
      paint: { 'fill-color': c.building },
    },
    // All edges first, so that crossings stay open.
    ...roads.map(([edge]) => edge),
    ...roads.map(([, face]) => face),
    {
      id: 'border',
      type: 'line',
      ...from('boundary'),
      filter: ['<=', ['get', 'admin_level'], 4],
      paint: {
        'line-color': c.border,
        'line-width': ['match', ['get', 'admin_level'], 2, 1.5, 0.75],
        'line-dasharray': [3, 2],
      },
    },
    ...labels,
  ];
  return { ...base, sources: { base: { type: 'vector', url: tiles } }, layers };
}
