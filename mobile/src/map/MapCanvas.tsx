'use dom';

import 'maplibre-gl/dist/maplibre-gl.css';
import './map.css';
import { useFonts } from 'expo-font';
import type { DOMProps } from 'expo/dom';
import {
  AttributionControl,
  Map as Engine,
  setWorkerUrl,
  type GeoJSONSource,
  type StyleSpecification,
} from 'maplibre-gl';
import { useEffect, useEffectEvent, useRef, useState, type CSSProperties } from 'react';
import type { Point } from '@/api/types';
import type { Box } from './geo';
import { addPins, drawPinsFor, pinFeatures, PIN_LAYERS, type PinColors, type Pins } from './pins';
import { CHOSEN_STREET, HIGH_BUILDINGS, streetFilter } from './style';
import { plainName, underPin, type Under } from './under';
import { workerCode } from './worker.gen';

export interface Viewed {
  box: Box;
  zoom: number;
  lat: number;
  lng: number;
  /** Not lying flat with the north on top. */
  turned: boolean;
}
/** Where to look. A new `id` moves the map there; the same one leaves the user's own view alone. */
export type Look =
  | { id: string; box: Box }
  | { id: string; lat: number; lng: number; zoom?: number }
  | { id: string; zoomBy: number }
  | { id: string; tilted: boolean };

interface MapCanvasProps {
  dom?: DOMProps;
  drawing: StyleSpecification;
  fonts: Record<string, number>;
  attribution: string;
  look: Look;
  /** Where the map before this one was left. */
  begin: Viewed | null;
  pins: Pins;
  pinColors: PinColors;
  /** A person's own position. */
  me: { lat: number; lng: number } | null;
  /** The line that names the makers of the map. */
  note: { ground: string; ink: string; font: string; corner: 'bottom-left' | 'bottom-right' };
  label: string;
  /** Turning and tilting. On a phone it would happen by accident all the time. */
  turns: boolean;
  /** A street drawn in colour. */
  street: string | null;
  /** Tell what lies under the middle. */
  reading: boolean;
  onMove: (view: Viewed) => Promise<void>;
  /** Keys of the places under the pressed pin. */
  onPlace: (keys: string[] | null) => Promise<void>;
  /** The name of a street was pressed. */
  onStreet: (name: string, at: Point) => Promise<void>;
  onUnder: (under: Under) => Promise<void>;
  /** Neither the engine nor its tiles arrived: show the sketch instead. */
  onFail: () => Promise<void>;
}

const PATIENCE_MS = 9000;
/** Before this zoom the tiles hold no small streets. */
const NAMES_ZOOM = 15;
/** A step of the arrow keys under a pin, in pixels: about eight metres among the houses. */
const STEP = 16;
const ARROWS: Record<string, [number, number]> = {
  ArrowUp: [0, -STEP],
  ArrowDown: [0, STEP],
  ArrowLeft: [-STEP, 0],
  ArrowRight: [STEP, 0],
};
const STREET_LAYERS = ['street-name', CHOSEN_STREET];
let workerReady = false;
function prepareWorker() {
  if (workerReady) return;
  workerReady = true;
  setWorkerUrl(URL.createObjectURL(new Blob([workerCode], { type: 'text/javascript' })));
}

/** Heights are drawn for every frame of a movement, so they are for devices with room to spare. */
const strong = () =>
  (navigator.hardwareConcurrency ?? 2) >= 4 &&
  ((navigator as { deviceMemory?: number }).deviceMemory ?? 4) >= 4;
const SLOW_FRAME_MS = 45;

/** Buildings with their height. The first movement among them is timed: too slow, and they lie flat again. */
function raiseBuildings(map: Engine) {
  if (!strong() || !map.getLayer(HIGH_BUILDINGS)) return;
  map.setLayoutProperty(HIGH_BUILDINGS, 'visibility', 'visible');
  let from = 0;
  let frames = 0;
  const count = () => frames++;
  const start = () => {
    from = map.getZoom() >= 16.5 ? performance.now() : 0;
    frames = 0;
  };
  const end = () => {
    if (!from || frames < 8) return;
    map.off('movestart', start);
    map.off('render', count);
    map.off('moveend', end);
    if ((performance.now() - from) / frames > SLOW_FRAME_MS)
      map.setLayoutProperty(HIGH_BUILDINGS, 'visibility', 'none');
  };
  map.on('movestart', start);
  map.on('render', count);
  map.on('moveend', end);
}

const still = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches;

function moveTo(map: Engine, look: Look, animate: boolean) {
  const options = { duration: animate && !still() ? 450 : 0 };
  if ('box' in look) map.fitBounds(look.box, { ...options, padding: 24, maxZoom: 16 });
  else if ('zoomBy' in look) map.zoomTo(map.getZoom() + look.zoomBy, options);
  else if ('tilted' in look)
    map.easeTo({
      ...options,
      pitch: look.tilted ? 55 : 0,
      bearing: look.tilted ? map.getBearing() : 0,
      zoom: look.tilted ? Math.max(map.getZoom(), 16.6) : map.getZoom(),
    });
  else map.easeTo({ ...options, center: [look.lng, look.lat], zoom: look.zoom ?? map.getZoom() });
}

/**
 * The street map with its pins. Runs in the browser, or in a web view inside the phone's app. Colours and language
 * are read once: whoever renders it gives it a new `key` when they change.
 */
export default function MapCanvas(props: MapCanvasProps) {
  const {
    drawing,
    fonts,
    attribution,
    look,
    begin,
    pins,
    pinColors,
    me,
    note,
    label,
    turns,
    street,
    reading,
  } = props;
  const box = useRef<HTMLDivElement>(null);
  const [map, setMap] = useState<Engine | null>(null);
  // Rounded down, so that pins are never closer together than they were counted.
  const [zoom, setZoom] = useState(0);
  const [fontsLoaded, fontError] = useFonts(fonts);
  const ready = fontsLoaded || fontError !== null;
  const moved = useEffectEvent(() => {
    if (!map) return;
    const [[w, s], [e, n]] = map.getBounds().toArray();
    const { lat, lng } = map.getCenter();
    const turned = map.getPitch() > 1 || Math.abs(map.getBearing()) > 1;
    void props.onMove({ box: [w, s, e, n], zoom: map.getZoom(), lat, lng, turned });
  });
  const told = useRef('');
  /** Once every tile of the view is there. The same answer is not given twice. */
  const read = useEffectEvent(() => {
    if (!map || !reading || map.getZoom() < NAMES_ZOOM || !map.getSource('base')) return;
    const names = (sourceLayer: string) => map.querySourceFeatures('base', { sourceLayer });
    const { lat, lng } = map.getCenter();
    const under = underPin(names('transportation_name'), names('place'), { lat, lng });
    const text = JSON.stringify(under);
    if (text === told.current) return;
    told.current = text;
    void props.onUnder(under);
  });
  const failed = useEffectEvent(() => void props.onFail());
  const pressed = useEffectEvent((keys: string[] | null) => void props.onPlace(keys));
  const pressedStreet = useEffectEvent((name: string, at: Point) => void props.onStreet(name, at));
  const start = useEffectEvent((node: HTMLDivElement): Engine | null => {
    try {
      prepareWorker();
      const engine = new Engine({
        container: node,
        style: drawing,
        attributionControl: false,
        dragRotate: turns,
        pitchWithRotate: turns,
        maxPitch: turns ? 60 : 0,
        minZoom: 4.5,
        maxZoom: 18.5,
        fadeDuration: 0,
        ...('lat' in look ? { center: [look.lng, look.lat], zoom: look.zoom ?? 13 } : {}),
        ...('box' in look ? { bounds: look.box, fitBoundsOptions: { padding: 24, maxZoom: 16 } } : {}),
        ...(begin ? { bounds: undefined, center: [begin.lng, begin.lat], zoom: begin.zoom } : {}),
      });
      if (reading) {
        // The engine's own steps are a hundred pixels wide: too far to put a pin on a door.
        const step = (event: KeyboardEvent) => {
          const by = ARROWS[event.key];
          if (!by || event.ctrlKey || event.altKey || event.metaKey) return;
          event.preventDefault();
          event.stopPropagation();
          engine.panBy(event.shiftKey ? [by[0] * 6, by[1] * 6] : by, { duration: 0 });
        };
        node.addEventListener('keydown', step, { capture: true });
      }
      if (!turns) {
        engine.touchZoomRotate.disableRotation();
        engine.keyboard.disableRotation();
      }
      drawPinsFor(engine, pinColors);
      engine.addControl(
        new AttributionControl({ compact: true, customAttribution: attribution }),
        note.corner,
      );
      return engine;
    } catch {
      // No WebGL, or a web view too old for the engine.
      return null;
    }
  });

  useEffect(() => {
    if (!ready || !box.current) return;
    const engine = start(box.current);
    if (!engine) {
      failed();
      return;
    }
    let drawn = false;
    const timer = setTimeout(() => !drawn && failed(), PATIENCE_MS);
    engine.on('sourcedata', (event) => {
      if (event.sourceId === 'base' && event.tile) drawn = true;
    });
    engine.on('error', () => !drawn && failed());
    engine.on('load', () => {
      raiseBuildings(engine);
      setMap(engine);
    });
    return () => {
      clearTimeout(timer);
      setMap(null);
      engine.remove();
    };
  }, [ready]);

  useEffect(() => {
    if (!map) return;
    const onEnd = () => moved();
    const onZoom = () => setZoom(Math.floor(map.getZoom() * 4) / 4);
    moved();
    onZoom();
    map.on('moveend', onEnd);
    map.on('zoom', onZoom);
    const onIdle = () => read();
    onIdle();
    map.on('idle', onIdle);
    const hits = ({ x, y }: { x: number; y: number }, layers: string[]) =>
      map.queryRenderedFeatures(
        [
          [x - 12, y - 12],
          [x + 12, y + 12],
        ],
        { layers: layers.filter((id) => map.getLayer(id)) },
      );
    map.on('click', ({ point, lngLat }) => {
      const [hit] = hits(point, PIN_LAYERS);
      if (typeof hit?.properties.box === 'string')
        return moveTo(map, { id: '', box: JSON.parse(hit.properties.box) as Box }, true);
      if (hit) return pressed(JSON.parse(String(hit.properties.keys)) as string[]);
      const [road] = hits(point, STREET_LAYERS);
      const name = plainName(road?.properties['name:ar']) || plainName(road?.properties.name);
      if (name) pressedStreet(name, { lat: lngLat.lat, lng: lngLat.lng });
      else pressed(null);
    });
    if (window.matchMedia('(hover: hover)').matches) {
      let asked = 0;
      map.on('mousemove', ({ point }) => {
        cancelAnimationFrame(asked);
        asked = requestAnimationFrame(() => {
          if (!map.getStyle()) return;
          map.getCanvas().style.cursor = hits(point, [...PIN_LAYERS, ...STREET_LAYERS]).length
            ? 'pointer'
            : '';
        });
      });
    }
    return () => {
      map.off('moveend', onEnd);
      map.off('zoom', onZoom);
      map.off('idle', onIdle);
    };
  }, [map]);

  const lookedAt = useRef(look.id);
  useEffect(() => {
    if (!map || lookedAt.current === look.id) return;
    lookedAt.current = look.id;
    moveTo(map, look, true);
  }, [map, look]);

  useEffect(() => {
    if (map?.getLayer(CHOSEN_STREET)) map.setFilter(CHOSEN_STREET, streetFilter(street));
  }, [map, street]);
  // Reading may be switched on while the map already lies still.
  useEffect(() => {
    if (map && reading) read();
  }, [map, reading]);

  const held = useRef<string>(undefined);
  useEffect(() => {
    if (!map) return;
    addPins(map, pinColors);
    const drawn = pinFeatures(pins, me, zoom);
    void map.getSource<GeoJSONSource>('pins')?.setData(drawn);
    // Another zoom joins and parts pins: the open list always holds what its pin counts.
    const marked = drawn.features.find(({ properties }) => properties?.on)?.properties?.keys as
      string | undefined;
    if (marked && marked !== held.current) pressed(JSON.parse(marked) as string[]);
    held.current = marked;
  }, [map, pins, pinColors, me, zoom]);

  const inks = { '--note-ground': note.ground, '--note-ink': note.ink, '--note-font': note.font };
  return (
    <div
      ref={box}
      role="region"
      aria-label={label}
      dir="ltr"
      className="market-map"
      style={inks as CSSProperties}
    />
  );
}
