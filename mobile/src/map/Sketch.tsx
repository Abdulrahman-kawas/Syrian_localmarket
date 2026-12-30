import { useState } from 'react';
import { StyleSheet, View } from 'react-native';
import Svg, { Circle, Path } from 'react-native-svg';
import type { MapPlace, Point, Uuid } from '@/api/types';
import { Icon } from '@/components/Icon';
import { Press } from '@/components/Press';
import { Txt } from '@/components/Txt';
import { useI18n } from '@/i18n';
import { useTheme } from '@/theme/ThemeProvider';
import { border, radius, space } from '@/theme/tokens';
import { MapKeys } from './MapKeys';
import { ringSteps, scatter } from './sketchPlan';

interface SketchProps {
  places: MapPlace[];
  /** Middle of the drawing: the person, or the middle of the governorate. */
  center: Point;
  /** What stands in the middle, in words. */
  centerName: string | null;
  selected: string | null;
  onPlace: (key: Uuid | string) => void;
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
  const { pins, km, steps } = scatter(places, center, room, step);
  const at = steps.indexOf(km);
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
            {centerName ? (
              <Txt variant="metaBold" style={[styles.free, { transform: [{ translateY: 20 }] }]}>
                {centerName}
              </Txt>
            ) : null}
            {pins.map(({ place, x, y }) => {
              const free = place.free_count === place.listing_count;
              const name = place.name ?? t('map.homes');
              const on = place.key === selected;
              return (
                <Press
                  key={place.key}
                  aria-label={`${name}. ${count('map.offers', place.listing_count)}`}
                  onPress={() => onPlace(place.key)}
                  style={[
                    styles.pin,
                    {
                      backgroundColor: free ? soft : deep,
                      borderColor: on ? colors.ink : colors.ground,
                      transform: [{ translateX: x }, { translateY: y }],
                    },
                  ]}
                >
                  {place.listing_count > 1 ? (
                    <Txt variant="bodyBold" color={free ? onSoft : onDeep} maxFontSizeMultiplier={1.1}>
                      {number(place.listing_count)}
                    </Txt>
                  ) : (
                    <Icon
                      name={place.kind === 'provider' ? 'shop' : 'give'}
                      size={20}
                      color={free ? onSoft : onDeep}
                    />
                  )}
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
  north: { position: 'absolute', top: space.sm, end: space.md, alignItems: 'center', gap: 2 },
});
