import { Image } from 'expo-image';
import { StyleSheet, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { Icon } from '@/components/Icon';
import { Motif, MOTIF_TILE } from '@/components/Motif';
import { Press } from '@/components/Press';
import { Txt } from '@/components/Txt';
import { useTheme } from '@/theme/ThemeProvider';
import { border, radius, size, space } from '@/theme/tokens';
import type { ChipProps, GovernorateViewProps, MainButtonProps, TabBarProps } from '../types';
import { Joint } from './Joint';

/** Five labelled stones on the base course, or a pillar of them. The current one is underlined, like the filters. */
export function TabBar({ tabs, current, onPress, rail }: TabBarProps) {
  const { colors, accent, soft, onSoft } = useTheme();
  const { bottom } = useSafeAreaInsets();
  return (
    <View
      role="tablist"
      style={[
        rail ? styles.rail : styles.tabs,
        { backgroundColor: colors.raised, borderColor: colors.line, paddingBottom: bottom },
      ]}
    >
      {tabs.map((tab) => {
        const on = tab.name === current;
        const ink = on ? accent : colors.inkSoft;
        return (
          <Press
            key={tab.name}
            role="tab"
            aria-selected={on}
            aria-label={tab.spoken}
            haptic
            onPress={() => onPress(tab.name)}
            style={[styles.tab, rail && styles.railTab, { borderColor: on ? accent : 'transparent' }]}
            pressedStyle={{ backgroundColor: colors.pressed }}
          >
            <View>
              <Icon name={tab.icon} color={ink} />
              {tab.badge ? (
                <View style={[styles.badge, { backgroundColor: soft, borderColor: colors.raised }]}>
                  <Txt variant="metaBold" color={onSoft} align="center" maxFontSizeMultiplier={1}>
                    {tab.badge}
                  </Txt>
                </View>
              ) : null}
            </View>
            <Txt variant="tab" color={ink} align="center" numberOfLines={1} adjustsFontSizeToFit>
              {tab.label}
            </Txt>
          </Press>
        );
      })}
    </View>
  );
}

const ICON_BLOCK = 50;

/** One dark stone. Its icon stands on the governorate's light stone; only the reserving button has the joint. */
export function MainButton({ label, note, icon, spoken, off, busy, reserves, onPress }: MainButtonProps) {
  const { colors, accent, soft, onSoft } = useTheme();
  const ink = off ? colors.inkSoft : colors.onStrong;
  const block = off ? colors.control : soft;
  return (
    <Press
      onPress={onPress}
      disabled={off}
      haptic
      aria-label={spoken}
      aria-disabled={off}
      aria-busy={busy}
      style={[styles.main, { backgroundColor: off ? colors.line : colors.strong }]}
      pressedStyle={{ backgroundColor: accent }}
    >
      {icon ? (
        <>
          <View style={[styles.iconBlock, { backgroundColor: block }]}>
            <Icon name={icon} color={off ? colors.ground : onSoft} />
          </View>
          {reserves ? (
            <View style={styles.iconJoint}>
              <Joint height={size.button} depth={12} color={block} />
            </View>
          ) : null}
        </>
      ) : null}
      <View style={styles.label}>
        <Txt variant="button" color={ink} align="center" numberOfLines={2} adjustsFontSizeToFit>
          {label}
        </Txt>
        {note ? (
          <Txt variant="meta" color={ink} align="center" numberOfLines={2} style={styles.note}>
            {note}
          </Txt>
        ) : null}
      </View>
    </Press>
  );
}

/** A word with a thick underline once chosen. */
export function Chip({ label, on, onPress }: ChipProps) {
  const { colors, accent } = useTheme();
  return (
    <Press
      role="radio"
      aria-checked={on}
      haptic
      onPress={onPress}
      style={[styles.chip, { borderColor: on ? accent : 'transparent' }]}
      pressedStyle={{ backgroundColor: colors.pressed }}
    >
      <Txt variant="bodyBold" color={on ? accent : colors.inkSoft}>
        {label}
      </Txt>
    </Press>
  );
}

const ROW = 84;

/** One governorate as a course of its own stone: colour, craft pattern, name and dish. */
export function GovernorateView({ item, name, craft, spoken, selected, onPress }: GovernorateViewProps) {
  const { deep, onDeep, pattern, soft } = useTheme();
  return (
    <Press
      role="radio"
      aria-checked={selected}
      aria-label={spoken}
      haptic
      onPress={onPress}
      style={[styles.governorate, { backgroundColor: deep }]}
      pressedStyle={{ backgroundColor: pattern }}
      focusStyle={{ outlineWidth: 3, outlineColor: onDeep, outlineOffset: -5, outlineStyle: 'solid' }}
    >
      <View style={styles.name}>
        <Txt variant="title" color={onDeep} numberOfLines={2} adjustsFontSizeToFit>
          {name}
        </Txt>
        <Txt variant="meta" color={onDeep} numberOfLines={2} style={styles.craft}>
          {craft}
        </Txt>
      </View>
      {selected ? <Icon name="check" color={onDeep} size={28} /> : null}
      <View style={styles.motif}>
        <View style={styles.pattern}>
          <Motif columns={2} rows={2} />
        </View>
      </View>
      <View style={[styles.dish, { backgroundColor: soft }]}>
        <Image source={item.dishImage} style={styles.dishImage} contentFit="cover" />
      </View>
    </Press>
  );
}

const styles = StyleSheet.create({
  tabs: { flexDirection: 'row', borderTopWidth: border.hairline },
  rail: { width: 92, paddingTop: space.md, gap: space.sm, borderEndWidth: border.hairline },
  railTab: {
    flexGrow: 0,
    flexShrink: 0,
    flexBasis: 'auto',
    height: size.tab + space.md,
    borderTopWidth: 0,
    borderStartWidth: 4,
  },
  tab: { flex: 1, height: size.tab, alignItems: 'center', justifyContent: 'center', borderTopWidth: 4 },
  badge: { position: 'absolute', top: -8, start: 19, minWidth: 23, borderWidth: 2, paddingHorizontal: 3 },
  main: {
    minHeight: size.button,
    flexDirection: 'row',
    alignItems: 'stretch',
    borderRadius: radius.control,
    overflow: 'hidden',
  },
  iconBlock: { width: ICON_BLOCK, alignItems: 'center', justifyContent: 'center' },
  iconJoint: { position: 'absolute', top: 0, start: ICON_BLOCK - 0.5 },
  label: { flex: 1, justifyContent: 'center', paddingHorizontal: space.lg, paddingVertical: space.xs },
  note: { marginTop: -6 },
  chip: { minHeight: size.touch, justifyContent: 'center', borderBottomWidth: 4, paddingTop: 4 },
  governorate: { minHeight: ROW, flexDirection: 'row', alignItems: 'center', overflow: 'hidden' },
  // The name takes what it needs; the pattern gives way.
  name: {
    flexGrow: 1,
    flexShrink: 0,
    maxWidth: '64%',
    paddingStart: space.gutter,
    paddingVertical: space.xs,
  },
  craft: { marginTop: -4 },
  motif: {
    width: MOTIF_TILE * 1.5,
    flexShrink: 1,
    alignSelf: 'stretch',
    overflow: 'hidden',
    // Where the row is wide, the dish still stands at its end.
    marginStart: 'auto',
  },
  pattern: { position: 'absolute', top: 0, start: 0 },
  dish: { width: ROW, minHeight: ROW, alignSelf: 'stretch', padding: 6, justifyContent: 'center' },
  dishImage: { width: '100%', aspectRatio: 1 },
});
