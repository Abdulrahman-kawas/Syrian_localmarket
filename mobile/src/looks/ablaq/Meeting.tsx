import { useEffect, useEffectEvent, useState } from 'react';
import { StyleSheet, View } from 'react-native';
import Animated, {
  Easing,
  useAnimatedStyle,
  useReducedMotion,
  useSharedValue,
  withTiming,
} from 'react-native-reanimated';
import Svg, { Path } from 'react-native-svg';
import { scheduleOnRN } from 'react-native-worklets';
import { Txt } from '@/components/Txt';
import { useI18n } from '@/i18n';
import { useTheme } from '@/theme/ThemeProvider';
import { motion, space } from '@/theme/tokens';
import type { MeetingProps, ReceiptViewProps } from '../types';
import { PatternBand } from './Course';
import { jointEdge } from './jointPath';
import { ablaq } from './tokens';

const HEIGHT = 150;
const DEPTH = 28;
const APART = 26;
/** The two stones keep their daylight colours at night: they lie on the governorate's deep ground. */
const day = ablaq.colors.light;

/**
 * The end of a handover: the giver's stone and the receiver's stone lock into one course, set in the
 * governorate's colour. Slides once when `together` turns true; shown already locked if it starts true.
 */
export function Meeting({ from, giver, to, receiver, together, onTogether }: MeetingProps) {
  const { direction } = useI18n();
  const { deep } = useTheme();
  const still = useReducedMotion();
  const [width, setWidth] = useState(0);
  const apart = useSharedValue(together ? 0 : APART);
  const sign = direction === 'rtl' ? -1 : 1;
  const finish = useEffectEvent(() => onTogether?.());

  useEffect(() => {
    if (!together) {
      apart.set(APART);
      return;
    }
    // Opened on a handover that already ended: the stones are simply together.
    if (apart.get() === 0) return;
    const done = () => finish();
    apart.set(
      withTiming(0, { duration: still ? 0 : motion.lock, easing: Easing.in(Easing.cubic) }, (finished) => {
        'worklet';
        if (finished) scheduleOnRN(done);
      }),
    );
  }, [together, still, apart]);

  const startStyle = useAnimatedStyle(() => ({ transform: [{ translateX: -sign * apart.get() }] }));
  const endStyle = useAnimatedStyle(() => ({ transform: [{ translateX: sign * apart.get() }] }));

  const half = width / 2;
  const flip = { transform: [{ scaleX: sign }] };
  return (
    <View
      accessible
      aria-label={`${from} ${giver}. ${to} ${receiver}.`}
      style={[styles.ground, { backgroundColor: deep }]}
    >
      <View style={styles.course} onLayout={(event) => setWidth(event.nativeEvent.layout.width)}>
        {width > 0 ? (
          <>
            <Animated.View style={[styles.stone, { width: half, end: 0 }, endStyle]}>
              <View style={[styles.shape, flip]}>
                <Svg width={half} height={HEIGHT}>
                  <Path d={`M0 0${jointEdge(HEIGHT, DEPTH)}H${half}V0Z`} fill={day.ground} />
                </Svg>
              </View>
              <Words label={to} name={receiver} ink={day.ink} afterJoint />
            </Animated.View>
            <Animated.View style={[styles.stone, { width: half, start: 0 }, startStyle]}>
              <View style={[styles.shape, flip]}>
                <Svg width={half + DEPTH + 4} height={HEIGHT} style={styles.overflow}>
                  <Path d={`M0 0H${half}${jointEdge(HEIGHT, DEPTH, half)}H0Z`} fill={day.strong} />
                </Svg>
              </View>
              <Words label={from} name={giver} ink={day.onStrong} />
            </Animated.View>
          </>
        ) : null}
      </View>
    </View>
  );
}

interface WordsProps {
  label: string;
  name: string;
  ink: string;
  afterJoint?: boolean;
}
function Words({ label, name, ink, afterJoint }: WordsProps) {
  return (
    <View style={afterJoint && styles.afterJoint}>
      <Txt variant="bodyBold" color={ink} align="center">
        {label}
      </Txt>
      <Txt variant="title" color={ink} align="center" numberOfLines={1} adjustsFontSizeToFit>
        {name}
      </Txt>
    </View>
  );
}

export function Receipt({ meeting, title, children }: ReceiptViewProps) {
  return (
    <View>
      {meeting}
      <PatternBand height={20} />
      <View style={styles.receipt}>
        <Txt variant="title" role="heading" align="center">
          {title}
        </Txt>
        {children}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  ground: { paddingVertical: space.lg, overflow: 'hidden' },
  course: { height: HEIGHT, marginHorizontal: space.gutter },
  stone: {
    position: 'absolute',
    top: 0,
    height: HEIGHT,
    justifyContent: 'center',
    paddingHorizontal: space.sm,
  },
  // Drawn left to right, then mirrored as a whole, so the tongue always reaches the receiver's stone.
  shape: { position: 'absolute', top: 0, start: 0, end: 0, height: HEIGHT, direction: 'ltr' },
  overflow: { overflow: 'visible' },
  afterJoint: { paddingStart: DEPTH },
  receipt: { padding: space.gutter, gap: space.md },
});
