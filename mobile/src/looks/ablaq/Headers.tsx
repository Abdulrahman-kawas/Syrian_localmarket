import { StatusBar } from 'expo-status-bar';
import { StyleSheet, useWindowDimensions, View } from 'react-native';
import Animated, { useAnimatedStyle } from 'react-native-reanimated';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { Icon } from '@/components/Icon';
import { Motif, MOTIF_TILE } from '@/components/Motif';
import { Press } from '@/components/Press';
import { Txt } from '@/components/Txt';
import { useTheme } from '@/theme/ThemeProvider';
import { home, size, space } from '@/theme/tokens';
import type { HomeHeaderProps, ScreenHeaderProps } from '../types';
import { StripedCourse } from './Course';
import { Joint } from './Joint';

/** Header of every inner screen: quiet stone, with the governorate only in the thin course below. */
export function ScreenHeader({ title, back, action }: ScreenHeaderProps) {
  const { colors, scheme } = useTheme();
  const { top } = useSafeAreaInsets();
  return (
    <View style={{ backgroundColor: colors.ground, paddingTop: top }}>
      <StatusBar style={scheme === 'dark' ? 'light' : 'dark'} />
      <View style={styles.bar}>
        {back ? (
          <Press
            onPress={back.onPress}
            aria-label={back.label}
            style={styles.back}
            pressedStyle={{ backgroundColor: colors.pressed }}
          >
            <Icon name="back" />
          </Press>
        ) : null}
        <Txt variant="title" role="heading" numberOfLines={1} adjustsFontSizeToFit style={styles.title}>
          {title}
        </Txt>
        {action}
      </View>
      <StripedCourse height={4} />
    </View>
  );
}

const STRIP = 8;
const NAME = home.closed - STRIP;
const UPPER = home.open - home.closed;

/** The front of a governorate: its colour, its craft and its name. The upper half slides away on scroll. */
export function HomeHeader({ governorate, summary, onPlace, actions, offset, children }: HomeHeaderProps) {
  const { deep, onDeep, pattern } = useTheme();
  const { top } = useSafeAreaInsets();
  const columns = useWindowDimensions().width < 400 ? 2 : 3;
  const slide = useAnimatedStyle(() => ({
    transform: [{ translateY: -Math.min(Math.max(offset?.get() ?? 0, 0), UPPER) }],
  }));
  const focus = { outlineWidth: 3, outlineColor: onDeep, outlineOffset: -4, outlineStyle: 'solid' as const };
  return (
    <View style={styles.header}>
      <StatusBar style="light" />
      {/* Keeps the clock and battery readable while the rest slides under it. */}
      <View style={[styles.status, { height: top, backgroundColor: deep }]} />
      <Animated.View style={[{ paddingTop: top }, slide]}>
        <View style={{ backgroundColor: deep }}>
          <View style={[styles.motif, { width: MOTIF_TILE * columns }]}>
            <Motif columns={columns} rows={2} />
            <View style={styles.joint}>
              <Joint height={UPPER + NAME} depth={20} color={deep} />
            </View>
          </View>
          <View style={[styles.upper, { paddingEnd: MOTIF_TILE * columns + space.xs }]}>
            <Txt variant="metaBold" color={onDeep} numberOfLines={2}>
              {summary}
            </Txt>
          </View>
          <View style={styles.nameRow}>
            <Press
              onPress={onPlace}
              style={styles.name}
              pressedStyle={{ backgroundColor: pattern }}
              focusStyle={focus}
            >
              <Txt variant="place" color={onDeep} numberOfLines={1} adjustsFontSizeToFit>
                {governorate}
              </Txt>
            </Press>
            {actions.map((action) => (
              <Press
                key={action.icon}
                aria-label={action.label}
                onPress={action.onPress}
                style={[styles.action, { backgroundColor: deep }]}
                pressedStyle={{ backgroundColor: pattern }}
                focusStyle={focus}
              >
                <Icon name={action.icon} color={onDeep} />
              </Press>
            ))}
          </View>
          <StripedCourse height={STRIP} />
        </View>
        {children}
      </Animated.View>
    </View>
  );
}

const styles = StyleSheet.create({
  bar: {
    minHeight: 60,
    flexDirection: 'row',
    alignItems: 'center',
    paddingHorizontal: space.gutter,
    gap: space.sm,
  },
  back: {
    width: size.touch,
    height: size.touch,
    marginStart: -space.md,
    alignItems: 'center',
    justifyContent: 'center',
  },
  title: { flex: 1 },
  header: { position: 'absolute', top: 0, start: 0, end: 0, zIndex: 2, overflow: 'hidden' },
  status: { position: 'absolute', top: 0, start: 0, end: 0, zIndex: 1 },
  motif: { position: 'absolute', top: 0, end: 0, height: UPPER + NAME, overflow: 'hidden' },
  joint: { position: 'absolute', top: 0, start: 0 },
  upper: { height: UPPER, justifyContent: 'center', paddingStart: space.gutter },
  nameRow: { height: NAME, flexDirection: 'row', alignItems: 'center', gap: 2, paddingEnd: space.xs },
  name: { flex: 1, height: NAME, justifyContent: 'center', paddingStart: space.gutter },
  action: { width: size.touch, height: size.touch, alignItems: 'center', justifyContent: 'center' },
});
