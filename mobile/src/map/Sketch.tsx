import { useEffect, useEffectEvent, useState } from 'react';
import { StyleSheet, View } from 'react-native';
import Svg, { Circle, Path } from 'react-native-svg';
import type { MapPlace, Point } from '@/api/types';
import { Icon } from '@/components/Icon';
import { Press } from '@/components/Press';
import { Txt } from '@/components/Txt';
import { useI18n } from '@/i18n';
import { parts } from '@/looks/parts';
import { useTheme } from '@/theme/ThemeProvider';
import { border, radius, space } from '@/theme/tokens';
import { offersIn } from './group';
import { MapKeys } from './MapKeys';
import { labelSpot, ringSteps, scatter } from './sketchPlan';

interface SketchProps {
  places: MapPlace[];
  /** Middle of the drawing: the person, or the middle of the governorate. */
  center: Point;
  /** What stands in the middle, in words. */
  centerName: string | null;
  selected: string | null;
  onPlace: (keys: string[]) => void;
}

const PIN = 40;

/**
 * The offers around one point without a street map: true directions (north is up) and true distances, from what
 * the phone already knows. For days without tiles or without a network.
 */
export function Sketch({ places, center, centerName, selected, onPlace }: SketchProps) {
  const { t, distance, count, number } = useI18n();
  const { colors, deep, onDeep, soft, onSoft } = useTheme();
  const [box, setBox] = useState({ width: 0, height: 0 });
  const [step, setStep] = useState<number | null>(null);
  const room = Math.min(box.width, box.height) / 2 - PIN / 2 - 4;
  const { pins, km, steps } = scatter(places, center, room, step, PIN + 2);
  const at = steps.indexOf(km);
  const beside = labelSpot(pins);
  // Another size or scale joins and parts pins: the open list always holds what its pin counts.
  const held = pins.find((pin) => pin.places.some((place) => place.key === selected));
  const keys = held?.places.map((place) => place.key).join('\n');
  const follow = useEffectEvent((list: string) => onPlace(list.split('\n')));
  useEffect(() => {
    if (keys) follow(keys);
  }, [keys]);
  const middle = { x: box.width / 2, y: box.height / 2 };
  return (
    <View
      style={[styles.fill, { backgroundColor: colors.band }]}
      onLayout={({ nativeEvent: { layout } }) => setBox({ width: layout.width, height: layout.height })}
    >
      {room > 0 ? (
        <>
          <Svg width={box.width} height={box.height} style={styles.rings}>
            {ringSteps(km).map((ring) => (
              <Circle
                key={ring}
                cx={middle.x}
                cy={middle.y}
                r={(ring / km) * room}
                stroke={colors.control}
                strokeWidth={1}
                strokeDasharray="4 6"
                fill="none"
              />
            ))}
            <Path
              d={`M${middle.x - 8} ${middle.y}h16M${middle.x} ${middle.y - 8}v16`}
              stroke={colors.ink}
              strokeWidth={2}
            />
          </Svg>
          <View style={styles.pinLayer}>
            {ringSteps(km).map((ring) => (
              <Txt
                key={ring}
                variant="meta"
                color={colors.inkSoft}
                style={[
                  styles.free,
                  {
                    transform: [{ translateX: 28 }, { translateY: -(ring / km) * room - 11 }],
                  },
                ]}
              >
                {distance(ring * 1000)}
              </Txt>
            ))}
            {centerName && beside ? (
              <Txt
                variant="metaBold"
                style={[styles.free, { transform: [{ translateX: beside.x }, { translateY: beside.y }] }]}
              >
                {centerName}
              </Txt>
            ) : null}
            {pins.map(({ key, places: here, x, y }) => {
              const offers = offersIn(here);
              const free = offers.free === offers.all;
              const name =
                here.length > 1 ? count('map.places', here.length) : (here[0].name ?? t('map.homes'));
              const on = here.some((place) => place.key === selected);
              const checked = here.length === 1 && here[0].verified;
              return (
                <Press
                  key={key}
                  aria-label={[name, checked && t('trust.verified'), count('map.offers', offers.all)]
                    .filter(Boolean)
                    .join('. ')}
                  onPress={() => onPlace(here.map((place) => place.key))}
                  style={[
                    styles.pin,
                    {
                      backgroundColor: free ? soft : deep,
                      borderColor: on ? colors.ink : colors.ground,
                      transform: [{ translateX: x }, { translateY: y }],
                    },
                  ]}
                >
                  {offers.all > 1 ? (
                    <Txt variant="bodyBold" color={free ? onSoft : onDeep} maxFontSizeMultiplier={1.1}>
                      {number(offers.all)}
                    </Txt>
                  ) : (
                    <Icon
                      name={here[0].kind === 'provider' ? 'shop' : 'give'}
                      size={20}
                      color={free ? onSoft : onDeep}
                    />
                  )}
                  {checked ? (
                    <View style={styles.mark}>
                      <parts.TrustMark kind="verified" />
                    </View>
                  ) : null}
                </Press>
              );
            })}
          </View>
        </>
      ) : null}
      <View style={styles.north}>
        <Txt variant="metaBold">{t('map.north')}</Txt>
        <Svg width={14} height={18}>
          <Path d="M7 1l6 8H1ZM7 9v9" fill={colors.ink} stroke={colors.ink} strokeWidth={2} />
        </Svg>
      </View>
      <MapKeys
        keys={[
          {
            icon: 'plus',
            label: t('map.closer'),
            disabled: at <= 0,
            onPress: () => setStep(steps[at - 1]),
          },
          {
            icon: 'minus',
            label: t('map.wider'),
            disabled: at >= steps.length - 1,
            onPress: () => setStep(steps[at + 1]),
          },
        ]}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  fill: { flex: 1, overflow: 'hidden' },
  rings: { position: 'absolute', top: 0, start: 0, end: 0 },
  // Everything is measured from the middle: east is on the right in every language.
  pinLayer: {
    position: 'absolute',
    top: 0,
    start: 0,
    end: 0,
    bottom: 0,
    alignItems: 'center',
    justifyContent: 'center',
  },
  free: { position: 'absolute' },
  pin: {
    position: 'absolute',
    width: PIN,
    height: PIN,
    borderWidth: border.control + 1,
    borderRadius: radius.control,
    alignItems: 'center',
    justifyContent: 'center',
  },
  mark: { position: 'absolute', top: -7, end: -7 },
  north: { position: 'absolute', top: space.sm, end: space.md, alignItems: 'center', gap: 2 },
});
