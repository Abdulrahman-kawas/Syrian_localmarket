import { useQuery } from '@tanstack/react-query';
import { useState } from 'react';
import { StyleSheet, View } from 'react-native';
import { api } from '@/api/endpoints';
import { useGovernorates } from '@/api/queries';
import type { Place, Point } from '@/api/types';
import { Banner } from '@/components/Banner';
import { Button } from '@/components/Button';
import { Field } from '@/components/Field';
import { Icon } from '@/components/Icon';
import { Loading } from '@/components/Loading';
import { Press } from '@/components/Press';
import { goBack, Screen } from '@/components/Screen';
import { Txt } from '@/components/Txt';
import { useI18n } from '@/i18n';
import { useSettled } from '@/lib/useSettled';
import type { Look } from '@/map/MapCanvas';
import { MapKeys } from '@/map/MapKeys';
import { StreetMap } from '@/map/StreetMap';
import { useMapLook } from '@/map/useMapLook';
import { usePickedPlace } from '@/state/pickedPlace';
import { readPosition, usePosition } from '@/state/position';
import { useTheme } from '@/theme/ThemeProvider';
import { border, space } from '@/theme/tokens';

const DAMASCUS: Point = { lat: 33.5102, lng: 36.2913 };
const STREET_ZOOM = 16.5;
const NO_PINS = { places: [], clusters: [], selected: null };

/** One exact point, chosen by moving the map under a fixed pin, by position, or by the name of a quarter. */
export default function PickPlaceScreen() {
  const { t, language } = useI18n();
  const { colors, accent, gov } = useTheme();
  const { tiles } = useMapLook();
  const { at: earlier, set } = usePickedPlace();
  const near = usePosition((s) => s.at);
  const here = useGovernorates()?.find((item) => item.code === gov.code)?.center;
  const first = earlier ?? near ?? here ?? DAMASCUS;
  const [look, setLook] = useState<Look>({
    id: 'start',
    ...first,
    zoom: earlier || near ? STREET_ZOOM : 13,
  });
  const [middle, setMiddle] = useState<Point | null>(null);
  const [broken, setBroken] = useState(false);
  const failed = broken || tiles === null;
  const [locating, setLocating] = useState(false);
  const [problem, setProblem] = useState(false);
  const [typed, setTyped] = useState('');
  const words = useSettled(typed.trim());
  const found = useQuery({
    queryKey: ['places', words],
    queryFn: ({ signal }) => api.places(words, undefined, signal),
    enabled: words.length >= 2,
  });

  const finish = (at: Point) => {
    set({ lat: at.lat, lng: at.lng });
    goBack();
  };
  const goTo = (place: Place) => {
    setTyped('');
    // Without a map the named quarter itself is the answer; with one it is where to start looking.
    if (failed) finish(place);
    else setLook({ id: place.id, lat: place.lat, lng: place.lng, zoom: 15 });
  };
  const goToMe = async () => {
    setLocating(true);
    setProblem(false);
    try {
      const { at } = await readPosition();
      if (failed) finish(at);
      else setLook({ id: `me ${Date.now()}`, ...at, zoom: STREET_ZOOM });
    } catch {
      setProblem(true);
    } finally {
      setLocating(false);
    }
  };

  return (
    <Screen
      flush
      scroll={false}
      title={t('post.location')}
      dock={
        failed ? (
          <Button
            kind="secondary"
            icon="locate"
            label={t('post.location.use')}
            busy={locating}
            onPress={() => void goToMe()}
          />
        ) : (
          <Button
            icon="pin"
            label={t('map.confirm')}
            disabled={middle === null}
            onPress={() => middle && finish(middle)}
          />
        )
      }
    >
      <View style={styles.top}>
        <Field
          hideLabel
          icon="search"
          label={t('pick.search')}
          placeholder={t('pick.search')}
          value={typed}
          onChangeText={setTyped}
          autoCorrect={false}
        />
      </View>
      {problem ? <Banner kind="error" text={t('location.failed')} /> : null}
      {words.length >= 2 && typed !== '' ? (
        <View>
          {found.data?.map((place) => (
            <Press
              key={place.id}
              onPress={() => goTo(place)}
              style={[styles.result, { borderColor: colors.line }]}
              pressedStyle={{ backgroundColor: colors.pressed }}
            >
              <Icon name="pin" size={20} color={accent} />
              <Txt variant="bodyBold">{language === 'ar' ? place.name_ar : place.name_en}</Txt>
            </Press>
          ))}
          {found.data?.length === 0 ? <Banner text={t('pick.none')} icon="search" /> : null}
        </View>
      ) : null}
      {failed ? (
        <>
          <Banner kind="urgent" icon="offline" text={t('pick.noMap')} />
          {tiles === null ? null : (
            <Button kind="quiet" label={t('map.retry')} onPress={() => setBroken(false)} />
          )}
        </>
      ) : tiles === undefined ? (
        <Loading text={t('map.loading')} />
      ) : (
        <View style={styles.map}>
          <StreetMap
            look={look}
            pins={NO_PINS}
            me={near}
            onMove={({ lat, lng }) => setMiddle({ lat, lng })}
            onPlace={() => {}}
            onFail={() => setBroken(true)}
          />
          <View style={styles.center} aria-hidden>
            <View style={styles.lift}>
              <Icon name="pin" size={44} color={colors.danger} />
            </View>
          </View>
          <MapKeys
            keys={[
              { icon: 'locate', label: t('feed.nearMe'), busy: locating, onPress: () => void goToMe() },
              {
                icon: 'plus',
                label: t('map.closer'),
                onPress: () => setLook({ id: `zoom ${Date.now()}`, zoomBy: 1 }),
              },
              {
                icon: 'minus',
                label: t('map.wider'),
                onPress: () => setLook({ id: `zoom ${Date.now()}`, zoomBy: -1 }),
              },
            ]}
          />
        </View>
      )}
      {failed ? null : (
        <View style={[styles.hint, { backgroundColor: colors.band }]}>
          <Txt variant="meta">{t('pick.hint')}</Txt>
        </View>
      )}
    </Screen>
  );
}

const styles = StyleSheet.create({
  top: { paddingHorizontal: space.gutter, paddingVertical: space.sm },
  result: {
    minHeight: 48,
    flexDirection: 'row',
    alignItems: 'center',
    gap: space.sm,
    paddingHorizontal: space.gutter,
    borderBottomWidth: border.hairline,
  },
  map: { flex: 1 },
  center: {
    position: 'absolute',
    top: 0,
    start: 0,
    end: 0,
    bottom: 0,
    alignItems: 'center',
    justifyContent: 'center',
    pointerEvents: 'none',
  },
  // The tip of the pin, not its middle, stands on the chosen point.
  lift: { marginBottom: 38 },
  hint: { paddingHorizontal: space.gutter, paddingVertical: space.sm },
});
