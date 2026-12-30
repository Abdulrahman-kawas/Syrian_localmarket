import { router } from 'expo-router';
import { useEffect, useMemo, useState } from 'react';
import { ScrollView, StyleSheet, View } from 'react-native';
import { useGovernorates, useMapView, useOffersOf } from '@/api/queries';
import type { MapFilters, MapPlace } from '@/api/types';
import { Banner } from '@/components/Banner';
import { Icon } from '@/components/Icon';
import { Loading } from '@/components/Loading';
import { LocationProblem } from '@/components/LocationProblem';
import { OfferRow } from '@/components/OfferRow';
import { Press } from '@/components/Press';
import { Txt } from '@/components/Txt';
import { useI18n } from '@/i18n';
import { useNow } from '@/lib/useNow';
import { parts } from '@/looks/parts';
import { usePosition } from '@/state/position';
import { useTheme } from '@/theme/ThemeProvider';
import { elevation, radius, size, space } from '@/theme/tokens';
import { boxAround, roundBox, type Box } from './geo';
import { offersIn } from './group';
import type { Look, Viewed } from './MapCanvas';
import { MapKeys } from './MapKeys';
import { Sketch } from './Sketch';
import { StreetMap } from './StreetMap';
import { useMapLook } from './useMapLook';

const DAMASCUS = { lat: 33.5102, lng: 36.2913 };
const NOTHING: MapPlace[] = [];
const REST_MS = 300;
const START_KM = 2;
const SKETCH_KM = 25;
/** Offers the API lists by number in one request. */
const MOST = 50;

/** Offers where they are. Streets when tiles arrive, a true-to-scale sketch when they do not. */
export function OfferMap({ filters }: { filters: MapFilters }) {
  const { t, language, count } = useI18n();
  const { colors, gov } = useTheme();
  const me = usePosition((s) => s.at);
  const locate = usePosition((s) => s.locate);
  const locating = usePosition((s) => s.status === 'asking');
  const problem = usePosition((s) => (s.status === 'denied' || s.status === 'failed' ? s.status : null));
  const here = useGovernorates()?.find((item) => item.code === gov.code);
  const middle = me ?? here?.center ?? DAMASCUS;
  const { tiles } = useMapLook();

  const [failed, setFailed] = useState(false);
  const sketch = failed || tiles === null;
  const [asked, setLook] = useState<Look | null>(null);
  // Until somebody moves the map it shows my surroundings, or my governorate while my place is unknown.
  const look = useMemo<Look>(
    () =>
      asked ??
      (me
        ? { id: 'near', box: boxAround(me, START_KM) }
        : { id: `gov ${here?.code ?? ''}`, box: here?.bbox ?? boxAround(DAMASCUS, 8) }),
    [asked, me, here],
  );
  const [view, setView] = useState<Viewed | null>(null);
  const [rested, setRested] = useState<{ box: Box; zoom: number } | null>(null);
  // Ask only once the map has come to rest.
  useEffect(() => {
    if (!view) return;
    const timer = setTimeout(() => setRested({ box: roundBox(view.box), zoom: view.zoom }), REST_MS);
    return () => clearTimeout(timer);
  }, [view]);

  const data = useMapView(
    sketch ? roundBox(boxAround(middle, SKETCH_KM)) : (rested?.box ?? null),
    sketch ? 14 : (rested?.zoom ?? 0),
    filters,
  );
  const places = data.data?.places ?? NOTHING;
  const clusters = data.data?.clusters ?? [];
  // Kept as it is while the map moves on to other places.
  const [open, setOpen] = useState<MapPlace[]>(NOTHING);
  const selected = open[0]?.key ?? null;
  const openPin = (keys: string[] | null) =>
    setOpen(keys ? places.filter(({ key }) => keys.includes(key)) : NOTHING);
  const total = offersIn(places).all;

  const goToMe = async () => {
    const end = await locate();
    const at = usePosition.getState().at;
    if (end === 'unsupported') router.push('/unsupported');
    if (end === 'ok' && at) setLook({ id: `me ${Date.now()}`, ...at, zoom: 15 });
  };
  const zoomBy = (by: number) => setLook({ id: `zoom ${Date.now()}`, zoomBy: by });

  return (
    <View style={styles.fill}>
      {sketch && tiles !== null ? (
        <Banner
          kind="urgent"
          icon="offline"
          text={t('map.sketch')}
          action={{ label: t('map.retry'), onPress: () => setFailed(false) }}
        />
      ) : null}
      {problem ? <LocationProblem denied={problem === 'denied'} /> : null}
      <View style={styles.fill}>
        {tiles === undefined ? (
          <Loading text={t('map.loading')} />
        ) : sketch ? (
          <Sketch
            places={places}
            center={middle}
            centerName={me ? t('map.me') : gov.name[language]}
            selected={selected}
            onPlace={openPin}
          />
        ) : (
          <>
            <StreetMap
              look={look}
              pins={{ places, clusters, selected }}
              me={me}
              onMove={setView}
              onPlace={openPin}
              onFail={() => setFailed(true)}
            />
            <MapKeys
              keys={[
                { icon: 'locate', label: t('feed.nearMe'), busy: locating, onPress: () => void goToMe() },
                { icon: 'plus', label: t('map.closer'), onPress: () => zoomBy(1) },
                { icon: 'minus', label: t('map.wider'), onPress: () => zoomBy(-1) },
              ]}
            />
          </>
        )}
        {data.isError && places.length === 0 ? (
          <View style={[styles.note, { backgroundColor: colors.raised }]}>
            <Loading error={data.error} onRetry={() => void data.refetch()} />
          </View>
        ) : data.isSuccess && open.length === 0 && !data.isPlaceholderData && clusters.length === 0 ? (
          <View
            style={[
              styles.count,
              sketch ? styles.countLow : styles.countHigh,
              { backgroundColor: colors.raised },
            ]}
            aria-live="polite"
          >
            <Txt variant="metaBold">{total > 0 ? count('map.offers', total) : t('map.none')}</Txt>
          </View>
        ) : null}
      </View>
      {open.length > 0 ? <PinPanel places={open} onClose={() => setOpen(NOTHING)} /> : null}
    </View>
  );
}

/** What one pin holds. Under the map, not over it, so the pin stays in sight. */
function PinPanel({ places, onClose }: { places: MapPlace[]; onClose: () => void }) {
  const { t, count } = useI18n();
  const { colors } = useTheme();
  const now = useNow();
  const ids = places.flatMap((place) => place.listing_ids).slice(0, MOST);
  const offers = useOffersOf(ids);
  const cards = offers.data?.items ?? [];
  const { all } = offersIn(places);
  return (
    <View style={[styles.panel, elevation.sheet, { backgroundColor: colors.ground }]}>
      <parts.Edge />
      <View style={styles.panelHead}>
        <View style={styles.panelTitle}>
          <Txt variant="heading" role="heading" numberOfLines={1}>
            {places.length > 1 ? count('map.places', places.length) : (places[0].name ?? t('map.homes'))}
          </Txt>
          <Txt variant="meta" color={colors.inkSoft}>
            {count('map.offers', all)}
          </Txt>
        </View>
        <Press
          aria-label={t('action.close')}
          onPress={onClose}
          style={styles.close}
          pressedStyle={{ backgroundColor: colors.pressed }}
        >
          <Icon name="close" size={22} />
        </Press>
      </View>
      <ScrollView>
        {cards.map((card, index) => (
          <OfferRow
            key={card.id}
            card={card}
            index={index}
            now={now}
            onPress={(id) => router.push({ pathname: '/listing/[id]', params: { id } })}
          />
        ))}
        {all > ids.length ? (
          <Txt variant="meta" color={colors.inkSoft} align="center" style={styles.more}>
            {t('map.moreInList')}
          </Txt>
        ) : null}
        {offers.data ? null : <Loading error={offers.error} onRetry={() => void offers.refetch()} />}
      </ScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  fill: { flex: 1 },
  note: { position: 'absolute', top: space.md, start: space.md, end: space.md, borderRadius: radius.card },
  countHigh: { top: space.md },
  countLow: { bottom: space.md },
  count: {
    position: 'absolute',
    alignSelf: 'center',
    paddingHorizontal: space.md,
    paddingVertical: space.xs,
    borderRadius: radius.control,
    pointerEvents: 'none',
  },
  panel: {
    height: '46%',
    borderTopStartRadius: radius.sheet,
    borderTopEndRadius: radius.sheet,
    overflow: 'hidden',
  },
  panelHead: { flexDirection: 'row', alignItems: 'center', paddingStart: space.gutter },
  more: { padding: space.md },
  panelTitle: { flex: 1, paddingVertical: space.sm },
  close: { width: size.touch, height: size.touch, alignItems: 'center', justifyContent: 'center' },
});
