import { useState } from 'react';
import { StyleSheet, View } from 'react-native';
import Svg, { Circle, G, Path } from 'react-native-svg';
import { Txt } from '@/components/Txt';
import { useI18n } from '@/i18n';
import { governorates, type GovernorateCode } from '@/theme/governorates';
import { GovernorateScope, useTheme } from '@/theme/ThemeProvider';
import { CITY, CITY_RADIUS, governorateAt, SYRIA } from './syria';
import { outlines } from './syria.gen';

interface SyriaMapProps {
  offers: Partial<Record<GovernorateCode, number>>;
  selected: GovernorateCode;
  onPress: (code: GovernorateCode) => void;
}

/**
 * The country as fourteen stones, each in its own colour with its number of offers. Drawn by the app itself: no
 * tiles, no waiting. Hidden from screen readers and keyboards, because the same governorates stand in a list with it.
 */
export function SyriaMap({ offers, selected, onPress }: SyriaMapProps) {
  const [width, setWidth] = useState(0);
  const scale = width / SYRIA.width;
  // Damascus lies on its countryside, and the chosen outline on its neighbours.
  const order = [...governorates].sort((a, b) => rank(a.code, selected) - rank(b.code, selected));
  return (
    <View
      aria-hidden
      style={styles.map}
      onLayout={({ nativeEvent: { layout } }) => setWidth(layout.width)}
      onStartShouldSetResponder={() => true}
      onResponderRelease={({ nativeEvent: { locationX, locationY } }) =>
        onPress(governorateAt([locationX / scale, locationY / scale]))
      }
    >
      <View style={styles.drawing}>
        <Svg width="100%" height="100%" viewBox={`-4 -4 ${SYRIA.width + 8} ${SYRIA.height + 8}`}>
          {order.map(({ code }) => (
            <GovernorateScope key={code} code={code}>
              <Stone code={code} on={code === selected} />
            </GovernorateScope>
          ))}
        </Svg>
        {width > 0
          ? governorates.map(({ code }) => (
              <GovernorateScope key={code} code={code}>
                <Number at={outlines[code].at} scale={scale} n={offers[code] ?? 0} />
              </GovernorateScope>
            ))
          : null}
      </View>
    </View>
  );
}

const rank = (code: GovernorateCode, selected: GovernorateCode) =>
  code === CITY ? 2 : code === selected ? 1 : 0;

function Stone({ code, on }: { code: GovernorateCode; on: boolean }) {
  const { deep, colors } = useTheme();
  const edge = { stroke: on ? colors.ink : colors.ground, strokeWidth: on ? 12 : 5 };
  const [x, y] = outlines[code].at;
  if (code === CITY) return <Circle cx={x} cy={y} r={CITY_RADIUS} fill={deep} {...edge} />;
  return (
    <G>
      <Path d={outlines[code].path} fill={deep} strokeLinejoin="round" {...edge} />
    </G>
  );
}

const BOX = 40;
function Number({ at: [x, y], scale, n }: { at: readonly [number, number]; scale: number; n: number }) {
  const { onDeep } = useTheme();
  const { number } = useI18n();
  if (n === 0) return null;
  return (
    <View
      style={[
        styles.number,
        { transform: [{ translateX: x * scale - BOX / 2 }, { translateY: y * scale - BOX / 2 }] },
      ]}
    >
      <Txt variant="metaBold" color={onDeep} align="center" maxFontSizeMultiplier={1}>
        {number(n)}
      </Txt>
    </View>
  );
}

const styles = StyleSheet.create({
  map: { width: '100%', aspectRatio: SYRIA.width / SYRIA.height },
  // Places are counted from the left edge: east is on the right in every language.
  drawing: { ...StyleSheet.absoluteFill, direction: 'ltr', pointerEvents: 'none' },
  number: { position: 'absolute', width: BOX, height: BOX, justifyContent: 'center' },
});
