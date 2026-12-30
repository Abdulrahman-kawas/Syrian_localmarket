import { StyleSheet, View } from 'react-native';
import { Icon } from '@/components/Icon';
import { Press } from '@/components/Press';
import type { IconName } from '@/components/icons';
import { useTheme } from '@/theme/ThemeProvider';
import { border, elevation, radius, size, space } from '@/theme/tokens';

export interface MapKey {
  icon: IconName;
  label: string;
  onPress: () => void;
  busy?: boolean;
  disabled?: boolean;
}

/** Large keys for people who do not pinch. */
export function MapKeys({ keys }: { keys: readonly MapKey[] }) {
  const { colors } = useTheme();
  return (
    <View
      style={[styles.keys, elevation.card, { backgroundColor: colors.raised, borderColor: colors.control }]}
    >
      {keys.map(({ icon, label, onPress, busy, disabled }, i) => (
        <Press
          // By place: a key that changes its picture keeps the keyboard's focus.
          key={i}
          aria-label={label}
          aria-busy={busy}
          disabled={busy || disabled}
          onPress={onPress}
          style={[styles.key, i > 0 && { borderTopWidth: border.hairline, borderColor: colors.line }]}
          pressedStyle={{ backgroundColor: colors.pressed }}
        >
          <Icon name={icon} color={busy || disabled ? colors.line : colors.ink} />
        </Press>
      ))}
    </View>
  );
}

const styles = StyleSheet.create({
  keys: {
    position: 'absolute',
    end: space.md,
    bottom: space.xl,
    borderWidth: border.control,
    borderRadius: radius.control,
    overflow: 'hidden',
  },
  key: { width: size.touch, height: size.touch, alignItems: 'center', justifyContent: 'center' },
});
