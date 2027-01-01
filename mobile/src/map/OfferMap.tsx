import { router } from 'expo-router';
import { useEffect, useMemo, useState } from 'react';
import { Platform, StyleSheet, View } from 'react-native';
import { useGovernorates, useMapView, useOffersOf, useShops, useStreetShops } from '@/api/queries';
import type { GeoHit, MapFilters, MapPlace, Point, ShopPin } from '@/api/types';
import { Banner } from '@/components/Banner';
import { Button } from '@/components/Button';
import { Icon } from '@/components/Icon';
import { Loading } from '@/components/Loading';
import { LocationProblem } from '@/components/LocationProblem';
import { OfferRow } from '@/components/OfferRow';
import { Press } from '@/components/Press';
import { Txt } from '@/components/Txt';
import { useI18n } from '@/i18n';
import { addressText, numbered } from '@/lib/address';
import { openDirections } from '@/lib/openOutside';
import { useNow } from '@/lib/useNow';
import { roundPoint, usePosition } from '@/state/position';
import { useUser } from '@/state/session';
import { useTheme } from '@/theme/ThemeProvider';
import { border, elevation, radius, size, space } from '@/theme/tokens';
import { boxAround, roundBox, shopBox, type Box } from './geo';
import { GeoHits, useGeoHits, ZOOMS } from './GeoHits';
import { offersIn } from './group';
import type { Look, Viewed } from './MapCanvas';
import { MapKeys } from './MapKeys';
import { Panel } from './Panel';
import { SHOPS_FROM } from './pins';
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
/** Closer than this, the middle of the map is a good place to begin with a new shop. */
const TOWN_ZOOM = 13;

/** What was pressed. */
type Open =
  | { kind: 'places'; places: MapPlace[] }
  | { kind: 'shop'; shop: ShopPin }
  | { kind: 'street'; name: string; at: Point };

/**
 * Offers and shops where they are. Streets when tiles arrive, a true-to-scale sketch when they do not. Visitors
 * without an account see the shops, not what they offer.
 */
export function OfferMap({ filters }: { filters: MapFilters }) {
  const { t, language, count } = useI18n();
  const { colors, gov } = useTheme();
  const user = useUser();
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

  // The words may name bread, or a street. Once a place was chosen for them, everything there is shown.
  const words = filters.q ?? '';
  const [went, setWent] = useState<{ words: string; id: string } | null>(null);
  const there = went !== null && went.words === words;
  const wanted = there ? { ...filters, q: undefined } : filters;
  const hits = useGeoHits(words, middle, !there && !sketch);

  const seen = sketch ? roundBox(boxAround(middle, SKETCH_KM)) : (rested?.box ?? null);
  const data = useMapView(user ? seen : null, sketch ? 14 : (rested?.zoom ?? 0), wanted);
  const places = data.data?.places ?? NOTHING;
  const clusters = data.data?.clusters ?? [];
  // A filter asks for offers, and a shop without one is no answer to it.
  const filtered = Object.values(wanted).some((value) => value !== undefined);
  const shops = useShops(
    !sketch && !filtered && rested && rested.zoom >= SHOPS_FROM ? shopBox(rested.box) : null,
  );
  // Kept as it is while the map moves on to other places.
  const [open, setOpen] = useState<Open | null>(null);
  const openPin = (keys: string[] | null) => {
    const held = keys ? places.filter(({ key }) => keys.includes(key)) : NOTHING;
    const shop = keys ? shops.find(({ id }) => keys.includes(id)) : undefined;
    setOpen(held.length > 0 ? { kind: 'places', places: held } : shop ? { kind: 'shop', shop } : null);
  };
  const selected =
    open?.kind === 'places'
      ? open.places[0].key
      : open?.kind === 'shop'
        ? open.shop.id
        : there
          ? went.id
          : null;
  const total = offersIn(places).all;

  const goToMe = async () => {
    const end = await locate();
    const at = usePosition.getState().at;
    if (end === 'unsupported') router.push('/unsupported');
    if (end === 'ok' && at) setLook({ id: `me ${Date.now()}`, ...at, zoom: 15 });
  };
  const goTo = (hit: GeoHit) => {
    setWent({ words, id: hit.id });
    setLook({ id: `${hit.id} ${Date.now()}`, lat: hit.lat, lng: hit.lng, zoom: ZOOMS[hit.type] });
    setOpen(
      hit.type === 'street'
        ? { kind: 'street', name: hit.name_ar, at: { lat: hit.lat, lng: hit.lng } }
        : null,
    );
  };
  const zoomBy = (by: number) => setLook({ id: `zoom ${Date.now()}`, zoomBy: by });
  const turned = view?.turned ?? false;
  const hasShop = user?.providers.some(({ kind }) => kind !== 'individual') ?? false;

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
              pins={{ places, clusters, shops, unchecked: t('map.unchecked'), selected }}
              me={me}
              street={open?.kind === 'street' ? open.name : null}
              onMove={setView}
              onPlace={openPin}
              onStreet={(name, at) => setOpen({ kind: 'street', name, at: roundPoint(at) })}
              onFail={() => setFailed(true)}
            />
            <MapKeys
              keys={[
                { icon: 'locate', label: t('feed.nearMe'), busy: locating, onPress: () => void goToMe() },
                { icon: 'plus', label: t('map.closer'), onPress: () => zoomBy(1) },
                { icon: 'minus', label: t('map.wider'), onPress: () => zoomBy(-1) },
                ...(Platform.OS === 'web'
                  ? [
                      {
                        icon: turned ? ('north' as const) : ('cube' as const),
                        label: t(turned ? 'map.straight' : 'map.tilt'),
                        onPress: () => setLook({ id: `turn ${Date.now()}`, tilted: !turned }),
                      },
                    ]
                  : []),
              ]}
            />
            {hasShop || open ? null : (
              <Press
                onPress={() =>
                  router.push({
                    pathname: '/provider/new',
                    params:
                      view && view.zoom >= TOWN_ZOOM
                        ? { lat: view.lat.toFixed(5), lng: view.lng.toFixed(5) }
                        : {},
                  })
                }
                style={[
                  styles.add,
                  elevation.card,
                  { backgroundColor: colors.raised, borderColor: colors.control },
                ]}
                pressedStyle={{ backgroundColor: colors.pressed }}
              >
                <Icon name="shop" size={20} />
                <Txt variant="bodyBold">{t('map.addShop')}</Txt>
              </Press>
            )}
          </>
        )}
        {hits.data?.length && !there && !sketch ? (
          <View style={[styles.hits, elevation.card, { borderColor: colors.control }]}>
            <GeoHits hits={hits.data.slice(0, 3)} onHit={goTo} />
          </View>
        ) : data.isError && places.length === 0 ? (
          <View style={[styles.note, { backgroundColor: colors.raised }]}>
            <Loading error={data.error} onRetry={() => void data.refetch()} />
          </View>
        ) : data.isSuccess && !open && !data.isPlaceholderData && clusters.length === 0 ? (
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
      {open?.kind === 'places' ? (
        <PinPanel places={open.places} onClose={() => setOpen(null)} />
      ) : open?.kind === 'shop' ? (
        <ShopPanel shop={open.shop} onClose={() => setOpen(null)} />
      ) : open?.kind === 'street' ? (
        <StreetPanel name={open.name} at={open.at} onClose={() => setOpen(null)} />
      ) : null}
    </View>
  );
}

const openShop = (id: string) => router.push({ pathname: '/provider/[id]', params: { id } });

/** What one pin holds. */
function PinPanel({ places, onClose }: { places: MapPlace[]; onClose: () => void }) {
  const i18n = useI18n();
  const { t, count } = i18n;
  const { colors } = useTheme();
  const now = useNow();
  const ids = places.flatMap((place) => place.listing_ids).slice(0, MOST);
  const offers = useOffersOf(ids);
  const cards = offers.data?.items ?? [];
  const { all } = offersIn(places);
  const [first, ...others] = places;
  const alone = others.length === 0;
  const verified = alone && first.verified;
  const unchecked = alone && first.kind === 'provider' && !first.verified;
  return (
    <Panel
      title={alone ? (first.name ?? t('map.homes')) : count('map.places', places.length)}
      line={i18n.list([
        verified && t('trust.verified'),
        unchecked && t('map.unchecked'),
        count('map.offers', all),
      ])}
      verified={verified}
      onClose={onClose}
    >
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
    </Panel>
  );
}

/** A shop whose offers are not on the map just now. */
function ShopPanel({ shop, onClose }: { shop: ShopPin; onClose: () => void }) {
  const i18n = useI18n();
  const { t, count } = i18n;
  return (
    <Panel
      short
      title={shop.name}
      line={i18n.list([
        t(shop.verified ? 'trust.verified' : 'map.unchecked'),
        t(`kind.${shop.kind}`),
        shop.live_offers === null
          ? null
          : shop.live_offers > 0
            ? count('map.offers', shop.live_offers)
            : t('map.noOffer'),
      ])}
      verified={shop.verified}
      onClose={onClose}
    >
      <View style={styles.body}>
        {shop.address ? <Txt>{addressText(shop.address, null, i18n)}</Txt> : null}
        <View style={styles.pair}>
          <View style={styles.half}>
            <Button icon="shop" label={t('map.openShop')} onPress={() => openShop(shop.id)} />
          </View>
          <View style={styles.half}>
            <Button
              kind="secondary"
              icon="directions"
              label={t('listing.directions')}
              onPress={() => openDirections(shop, shop.name)}
            />
          </View>
        </View>
      </View>
    </Panel>
  );
}

/** The shops of one street, as one walks past them. */
function StreetPanel({ name, at, onClose }: { name: string; at: Point; onClose: () => void }) {
  const i18n = useI18n();
  const { t, count } = i18n;
  const { colors } = useTheme();
  const shops = useStreetShops(name, at);
  const items = shops.data?.items;
  return (
    <Panel
      short
      title={name}
      line={items ? (items.length > 0 ? count('map.shops', items.length) : t('map.noShops')) : ''}
      onClose={onClose}
    >
      <View role="list">
        {items?.map((shop) => (
          <Press
            key={shop.id}
            onPress={() => openShop(shop.id)}
            style={[styles.row, { borderColor: colors.line }]}
            pressedStyle={{ backgroundColor: colors.pressed }}
          >
            <Icon name="shop" size={20} color={shop.live_offers ? colors.ink : colors.inkSoft} />
            <View style={styles.words}>
              <Txt variant="bodyBold" numberOfLines={1}>
                {shop.name}
              </Txt>
              <Txt variant="meta" color={colors.inkSoft} numberOfLines={1}>
                {i18n.list([
                  t(`kind.${shop.kind}`),
                  numbered(shop.address, 'building', i18n),
                  shop.verified ? null : t('map.unchecked'),
                ])}
              </Txt>
            </View>
            {shop.live_offers ? <Txt variant="metaBold">{count('map.offers', shop.live_offers)}</Txt> : null}
          </Press>
        ))}
      </View>
      {items ? null : <Loading error={shops.error} onRetry={() => void shops.refetch()} />}
    </Panel>
  );
}

const styles = StyleSheet.create({
  fill: { flex: 1 },
  note: { position: 'absolute', top: space.md, start: space.md, end: space.md, borderRadius: radius.card },
  hits: {
    position: 'absolute',
    top: space.sm,
    start: space.sm,
    end: space.sm,
    maxWidth: 420,
    borderWidth: border.control,
    borderRadius: radius.control,
    overflow: 'hidden',
  },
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
  add: {
    position: 'absolute',
    start: space.md,
    // Above the line that names the makers of the map.
    bottom: space.xxl + space.md,
    minHeight: size.touch,
    flexDirection: 'row',
    alignItems: 'center',
    gap: space.sm,
    paddingHorizontal: space.md,
    borderWidth: border.control,
    borderRadius: radius.control,
  },
  more: { padding: space.md },
  body: { paddingHorizontal: space.gutter, paddingBottom: space.lg, gap: space.md },
  pair: { flexDirection: 'row', gap: space.sm },
  half: { flex: 1, minWidth: 0 },
  row: {
    minHeight: size.touch + space.sm,
    flexDirection: 'row',
    alignItems: 'center',
    gap: space.md,
    paddingHorizontal: space.gutter,
    paddingVertical: space.xs,
    borderTopWidth: border.hairline,
  },
  words: { flex: 1, minWidth: 0 },
});
