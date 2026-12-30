import { StyleSheet, View } from 'react-native';
import { parts } from '@/looks/parts';
import { useTheme } from '@/theme/ThemeProvider';
import { border, radius, size, space } from '@/theme/tokens';
import { Icon } from './Icon';
import type { IconName } from './icons';
import { Press } from './Press';
import { Txt } from './Txt';

export interface Option<T extends string> {
  value: T;
  label: string;
  icon?: IconName;
}

interface ChoiceProps<T extends string> {
  /** Read aloud as the name of the group. */
  label: string;
  options: readonly Option<T>[];
  value: T;
  onChange: (value: T) => void;
}

/** Filters over a list. Wraps, never scrolls sideways. */
export function Chips<T extends string>({ label, options, value, onChange }: ChoiceProps<T>) {
  return (
    <View role="radiogroup" aria-label={label} style={styles.chips}>
      {options.map((option) => (
        <parts.Chip
          key={option.value}
          label={option.label}
          on={option.value === value}
          onPress={() => onChange(option.value)}
        />
      ))}
    </View>
  );
}

/** Two to four exclusive views or settings, cut from one stone. With `iconOnly` the label is only spoken. */
export function Segmented<T extends string>({
  label,
  options,
  value,
  onChange,
  iconOnly,
}: ChoiceProps<T> & { iconOnly?: boolean }) {
  const { colors } = useTheme();
  return (
    <View
      role="radiogroup"
      aria-label={label}
      style={[styles.segments, { borderColor: colors.control, backgroundColor: colors.raised }]}
    >
      {options.map((option, i) => {
        const on = option.value === value;
        const ink = on ? colors.onStrong : colors.ink;
        return (
          <Press
            key={option.value}
            role="radio"
            aria-checked={on}
            aria-label={option.label}
            haptic
            onPress={() => onChange(option.value)}
            style={[
              styles.segment,
              iconOnly ? styles.segmentIcon : styles.segmentWide,
              i > 0 && { borderStartWidth: border.control, borderColor: colors.control },
              on && { backgroundColor: colors.strong },
            ]}
            pressedStyle={on ? undefined : { backgroundColor: colors.line }}
          >
            {option.icon ? <Icon name={option.icon} color={ink} size={22} /> : null}
            {iconOnly ? null : (
              <Txt variant="bodyBold" color={ink} align="center" numberOfLines={2} style={styles.words}>
                {option.label}
              </Txt>
            )}
          </Press>
        );
      })}
    </View>
  );
}

const styles = StyleSheet.create({
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: space.lg },
  segments: {
    flexDirection: 'row',
    borderWidth: border.control,
    borderRadius: radius.control,
    overflow: 'hidden',
  },
  segment: {
    minHeight: size.touch,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: space.sm,
  },
  words: { flexShrink: 1 },
  segmentIcon: { width: size.touch },
  segmentWide: { flex: 1, paddingHorizontal: space.xs },
});
