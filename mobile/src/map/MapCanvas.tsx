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
import type { Box } from './geo';
import { addPins, drawPinsFor, pinFeatures, PIN_LAYERS, type PinColors, type Pins } from './pins';
import { workerCode } from './worker.gen';

export interface Viewed {
  box: Box;
  zoom: number;
  lat: number;
  lng: number;
}
/** Where to look. A new `id` moves the map there; the same one leaves the user's own view alone. */
export type Look =
  | { id: string; box: Box }
  | { id: string; lat: number; lng: number; zoom?: number }
  | { id: string; zoomBy: number };

interface MapCanvasProps {
  dom?: DOMProps;
  drawing: StyleSpecification;
  fonts: Record<string, number>;
  attribution: string;
  look: Look;
  pins: Pins;
  pinColors: PinColors;
  /** A person's own position. */
  me: { lat: number; lng: number } | null;
  /** The line that names the makers of the map. */
  note: { ground: string; ink: string; font: string; corner: 'bottom-left' | 'bottom-right' };
  label: string;
  onMove: (view: Viewed) => Promise<void>;
  onPlace: (key: string | null) => Promise<void>;
  /** Neither the engine nor its tiles arrived: show the sketch instead. */
  onFail: () => Promise<void>;
}

const PATIENCE_MS = 9000;
let workerReady = false;
function prepareWorker() {
  if (workerReady) return;
  workerReady = true;
  setWorkerUrl(URL.createObjectURL(new Blob([workerCode], { type: 'text/javascript' })));
}

const still = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches;

function moveTo(map: Engine, look: Look, animate: boolean) {
  const options = { duration: animate && !still() ? 450 : 0 };
  if ('box' in look) map.fitBounds(look.box, { ...options, padding: 24, maxZoom: 16 });
  else if ('zoomBy' in look) map.zoomTo(map.getZoom() + look.zoomBy, options);
  else map.easeTo({ ...options, center: [look.lng, look.lat], zoom: look.zoom ?? map.getZoom() });
}

/**
 * The street map with its pins. Runs in the browser, or in a web view inside the phone's app. Colours and language
 * are read once: whoever renders it gives it a new `key` when they change.
 */
export default function MapCanvas(props: MapCanvasProps) {
  const { drawing, fonts, attribution, look, pins, pinColors, me, note, label } = props;
  const box = useRef<HTMLDivElement>(null);
  const [map, setMap] = useState<Engine | null>(null);
  const [fontsLoaded, fontError] = useFonts(fonts);
  const ready = fontsLoaded || fontError !== null;
  const moved = useEffectEvent(() => {
    if (!map) return;
    const [[w, s], [e, n]] = map.getBounds().toArray();
    const { lat, lng } = map.getCenter();
    void props.onMove({ box: [w, s, e, n], zoom: map.getZoom(), lat, lng });
  });
  const failed = useEffectEvent(() => void props.onFail());
  const pressed = useEffectEvent((key: string | null) => void props.onPlace(key));
  const start = useEffectEvent((node: HTMLDivElement): Engine | null => {
    try {
      prepareWorker();
      const engine = new Engine({
        container: node,
        style: drawing,
        attributionControl: false,
        dragRotate: false,
        pitchWithRotate: false,
        maxPitch: 0,
        minZoom: 4.5,
        maxZoom: 18.5,
        fadeDuration: 0,
        ...('lat' in look ? { center: [look.lng, look.lat], zoom: look.zoom ?? 13 } : {}),
        ...('box' in look ? { bounds: look.box, fitBoundsOptions: { padding: 24, maxZoom: 16 } } : {}),
      });
      engine.touchZoomRotate.disableRotation();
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
    engine.on('load', () => setMap(engine));
    return () => {
      clearTimeout(timer);
      setMap(null);
      engine.remove();
    };
  }, [ready]);

  useEffect(() => {
    if (!map) return;
    const onEnd = () => moved();
    moved();
    map.on('moveend', onEnd);
    map.on('click', (event) => {
      const [hit] = map.queryRenderedFeatures(
        [
          [event.point.x - 12, event.point.y - 12],
          [event.point.x + 12, event.point.y + 12],
        ],
        { layers: PIN_LAYERS.filter((id) => map.getLayer(id)) },
      );
      if (!hit) return pressed(null);
      if (typeof hit.properties.box === 'string') {
        moveTo(map, { id: '', box: JSON.parse(hit.properties.box) as Box }, true);
      } else pressed(String(hit.properties.key));
    });
    return () => void map.off('moveend', onEnd);
  }, [map]);

  const lookedAt = useRef(look.id);
  useEffect(() => {
    if (!map || lookedAt.current === look.id) return;
    lookedAt.current = look.id;
    moveTo(map, look, true);
  }, [map, look]);

  useEffect(() => {
    if (!map) return;
    addPins(map, pinColors);
    void map.getSource<GeoJSONSource>('pins')?.setData(pinFeatures(pins, me));
  }, [map, pins, pinColors, me]);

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
