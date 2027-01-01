import { useState, type ReactNode } from 'react';
import { ScrollView, StyleSheet, View } from 'react-native';
import { useGovernorates } from '@/api/queries';
import type { GeoHit, Point } from '@/api/types';
import { Banner } from '@/components/Banner';
import { Button } from '@/components/Button';
import { Field } from '@/components/Field';
import { Icon } from '@/components/Icon';
import { Loading } from '@/components/Loading';
import { LocationProblem } from '@/components/LocationProblem';
import { OneOf } from '@/components/Options';
import { Screen } from '@/components/Screen';
import { Txt } from '@/components/Txt';
import { useI18n } from '@/i18n';
import { useSettled } from '@/lib/useSettled';
import type { Around } from '@/state/pickedPlace';
import { askPosition, usePosition } from '@/state/position';
import { useTheme } from '@/theme/ThemeProvider';
import { border, space } from '@/theme/tokens';
import { useWide } from '@/theme/wide';
import { GeoHits, useGeoHits, ZOOMS } from './GeoHits';
import type { Look, Viewed } from './MapCanvas';
import { MapKeys } from './MapKeys';
import type { Pins } from './pins';
import { StreetMap } from './StreetMap';
import type { Under } from './under';
import { useAround } from './useAround';
import { useMapLook } from './useMapLook';

const DAMASCUS: Point = { lat: 33.5102, lng: 36.2913 };
const NO_PINS: Pins = { places: [], clusters: [], shops: [], unchecked: '', selected: null };
/** From here on single houses can be told apart. */
const DOOR_ZOOM = 17;
const PANEL = 420;

interface PlacePickerProps {
  title: string;
  onBack?: () => void;
  /** Where to begin instead of at the person's own place. */
  start: Point | null;
  street: string | null;
  onPicked: (at: Point, around: Around | null) => void;
}

/**
 * One exact point: the pin stands in the middle and the map moves under it. The streets under the pin become
 * buttons. Without a map, a position or a name found by searching is the answer.
 */
export function PlacePicker({ title, onBack, start, street: earlier, onPicked }: PlacePickerProps) {
  const { t, language, distance } = useI18n();
  const { colors, gov } = useTheme();
  const wide = useWide();
  const { tiles } = useMapLook();
  const me = usePosition((s) => s.at);
  const here = useGovernorates()?.find((item) => item.code === gov.code)?.center;
  const [look, setLook] = useState<Look>({
    id: 'start',
    ...(start ?? me ?? here ?? DAMASCUS),
    zoom: start ? 17.5 : me ? 16.5 : 13,
  });
  const [view, setView] = useState<Viewed | null>(null);
  const [under, setUnder] = useState<Under | null>(null);
  const [street, setStreet] = useState(earlier);
  const [broken, setBroken] = useState(false);
  const failed = broken || tiles === null;
  const [locating, setLocating] = useState(false);
  const [problem, setProblem] = useState<'denied' | 'failed' | null>(null);
  const [accuracy, setAccuracy] = useState<number | null>(null);
  const [typed, setTyped] = useState('');
  const words = useSettled(typed.trim());
  const close = view !== null && view.zoom >= DOOR_ZOOM;
  const around = useAround(close ? { lat: view.lat, lng: view.lng } : null, close ? under : null);
  const found = useGeoHits(words, view ?? me ?? here ?? DAMASCUS);
  // A street that no longer lies under the pin is not this place's street.
  const chosen = around.streets.some(({ name_ar }) => name_ar === street) ? street : null;

  const goTo = (hit: GeoHit) => {
    setTyped('');
    setAccuracy(null);
    if (hit.type === 'street') setStreet(hit.name_ar);
    // Without a map the named place itself is the answer; with one it is where to start looking.
    if (failed) onPicked({ lat: hit.lat, lng: hit.lng }, null);
    else setLook({ id: `${hit.id} ${Date.now()}`, lat: hit.lat, lng: hit.lng, zoom: ZOOMS[hit.type] });
  };
  const goToMe = async () => {
    setLocating(true);
    setProblem(null);
    const answer = await askPosition();
    setLocating(false);
    if (typeof answer === 'string') return setProblem(answer);
    setAccuracy(answer.accuracy);
    if (failed) onPicked(answer.at, null);
    else setLook({ id: `me ${Date.now()}`, ...answer.at, zoom: 18 });
  };
  const zoomBy = (by: number) => setLook({ id: `zoom ${Date.now()}`, zoomBy: by });
  const confirm = () => {
    if (!view) return;
    if (!close) return setLook({ id: `door ${Date.now()}`, lat: view.lat, lng: view.lng, zoom: 17.5 });
    onPicked(
      { lat: view.lat, lng: view.lng },
      { streets: around.streets, quarter: around.quarter, near: around.near, street: chosen },
    );
  };

  const search = (
    <View style={styles.search}>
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
  );
  const hits =
    words.length >= 2 && typed !== '' ? (
      <>
        <GeoHits hits={found.data ?? []} onHit={goTo} />
        {found.data?.length === 0 ? <Banner text={t('pick.none')} icon="search" /> : null}
        {found.error ? <Loading error={found.error} onRetry={() => void found.refetch()} /> : null}
      </>
    ) : null;
  const trouble = problem ? <LocationProblem denied={problem === 'denied'} /> : null;

  const answer = (
    <>
      <View style={styles.answer} aria-live="polite">
        {!close ? (
          <Txt>{t('pick.hint')}</Txt>
        ) : around.streets.length > 0 ? (
          <>
            <Txt variant="bodyBold">{t('pick.streets')}</Txt>
            <OneOf
              label={t('pick.streets')}
              value={chosen}
              onChange={setStreet}
              options={around.streets.map((item) => ({
                value: item.name_ar,
                label: (language === 'en' && item.name_en) || item.name_ar,
              }))}
            />
          </>
        ) : (
          <Txt>{t(around.settled ? 'pick.noStreets' : 'pick.hint')}</Txt>
        )}
        {accuracy !== null && close ? (
          <Txt variant="meta" color={colors.inkSoft}>
            {t('pick.accuracy', { value: distance(accuracy) })}
          </Txt>
        ) : null}
        {around.supported ? null : <Banner kind="error" text={t('pick.outside')} />}
      </View>
      <Button
        icon={close ? 'pin' : 'plus'}
        label={t(close ? 'map.confirm' : 'pick.closer')}
        disabled={view === null || !around.supported}
        onPress={confirm}
      />
    </>
  );
  const answerWithoutMap = (
    <Button
      kind="secondary"
      icon="locate"
      label={t('post.location.use')}
      busy={locating}
      onPress={() => void goToMe()}
    />
  );

  let map: ReactNode;
  if (failed) {
    map = (
      <>
        <Banner kind="urgent" icon="offline" text={t('pick.noMap')} />
        {tiles === null ? null : (
          <Button kind="quiet" label={t('map.retry')} onPress={() => setBroken(false)} />
        )}
      </>
    );
  } else if (tiles === undefined) map = <Loading text={t('map.loading')} />;
  else
    map = (
      <View style={styles.fill}>
        <StreetMap
          label={t('pick.map')}
          look={look}
          pins={NO_PINS}
          me={me}
          street={chosen}
          onMove={setView}
          onUnder={setUnder}
          onFail={() => setBroken(true)}
        />
        <View style={styles.center} aria-hidden>
          <View style={styles.lift}>
            <Icon name="pin" size={44} color={colors.danger} />
          </View>
        </View>
        <MapKeys
          keys={[
            {
              icon: 'locate',
              label: t('post.location.use'),
              busy: locating,
              onPress: () => void goToMe(),
            },
            { icon: 'plus', label: t('map.closer'), onPress: () => zoomBy(1) },
            { icon: 'minus', label: t('map.wider'), onPress: () => zoomBy(-1) },
          ]}
        />
      </View>
    );

  if (wide) {
    return (
      <Screen flush wall scroll={false} title={title} onBack={onBack}>
        <View style={styles.row}>
          <View style={[styles.panel, { borderColor: colors.line }]}>
            {search}
            <ScrollView style={styles.fill} keyboardShouldPersistTaps="handled">
              {trouble}
              {hits}
            </ScrollView>
            <View style={styles.foot}>{failed ? answerWithoutMap : answer}</View>
          </View>
          <View style={styles.fill}>{map}</View>
        </View>
      </Screen>
    );
  }
  return (
    <Screen flush wall scroll={false} title={title} onBack={onBack} dock={failed ? answerWithoutMap : answer}>
      {search}
      {trouble}
      {hits}
      {map}
    </Screen>
  );
}

const styles = StyleSheet.create({
  fill: { flex: 1 },
  row: { flex: 1, flexDirection: 'row' },
  panel: { width: PANEL, borderEndWidth: border.hairline },
  foot: { padding: space.gutter, gap: space.sm },
  search: { paddingHorizontal: space.gutter, paddingVertical: space.sm },
  answer: { gap: space.sm },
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
});
