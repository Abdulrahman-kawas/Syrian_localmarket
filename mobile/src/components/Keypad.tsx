import { StyleSheet, useWindowDimensions, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { useI18n } from '@/i18n';
import { useTheme } from '@/theme/ThemeProvider';
import { border, radius, seam, size, space } from '@/theme/tokens';
import { Icon } from './Icon';
import { Press } from './Press';
import { Txt } from './Txt';

const ROWS = [
  ['1', '2', '3'],
  ['4', '5', '6'],
  ['7', '8', '9'],
  ['', '0', 'erase'],
] as const;

/** What stands above and below the keys on the fullest screen: header, message, boxes, confirm button, tabs. */
const AROUND = 400;
const SMALLEST_KEY = 56;

interface KeypadProps {
  value: string;
  length: number;
  onChange: (value: string) => void;
  /** Called once, when the last digit goes in. There is no extra "confirm" to find. */
  onComplete?: (value: string) => void;
  disabled?: boolean;
}

/** Big keys in the same order as a phone, in both languages. */
export function Keypad({ value, length, onChange, onComplete, disabled }: KeypadProps) {
  const { colors } = useTheme();
  const { t, digits } = useI18n();
  const { height } = useWindowDimensions();
  const insets = useSafeAreaInsets();
  // On a small phone the keys give way, so that a wrong number and its message are seen together.
  const room = (height - insets.top - insets.bottom - AROUND) / ROWS.length;
  const keyHeight = Math.round(Math.min(size.handoverKey, Math.max(SMALLEST_KEY, room)));
  const press = (key: string) => {
    if (key === 'erase') return onChange(value.slice(0, -1));
    if (value.length >= length) return;
    const next = value + key;
    onChange(next);
    if (next.length === length) onComplete?.(next);
  };
  return (
    <View style={[styles.pad, { backgroundColor: colors.line, borderColor: colors.line }]}>
      {ROWS.map((row) => (
        <View key={row.join()} style={styles.row}>
          {row.map((key) =>
            key === '' ? (
              <View
                key="blank"
                style={[styles.key, { backgroundColor: colors.band, minHeight: keyHeight }]}
              />
            ) : (
              <Press
                key={key}
                haptic
                disabled={disabled}
                aria-label={key === 'erase' ? t('control.erase') : digits(key)}
                onPress={() => press(key)}
                style={[styles.key, { backgroundColor: colors.band, minHeight: keyHeight }]}
                pressedStyle={{ backgroundColor: colors.control }}
              >
                {key === 'erase' ? (
                  <Icon name="erase" size={30} />
                ) : (
                  <Txt variant="key" align="center">
                    {digits(key)}
                  </Txt>
                )}
              </Press>
            ),
          )}
        </View>
      ))}
    </View>
  );
}

/** The digits typed so far, one box each. */
export function CodeBoxes({ value, length, wrong }: { value: string; length: number; wrong?: boolean }) {
  const { colors, accent } = useTheme();
  const { digits } = useI18n();
  return (
    <View accessible aria-label={digits(value.split('').join(' '))} aria-live="polite" style={styles.boxes}>
      {Array.from({ length }, (_, i) => {
        const current = i === value.length;
        return (
          <View
            key={i}
            style={[
              styles.box,
              {
                backgroundColor: colors.raised,
                borderColor: wrong ? colors.danger : current ? accent : colors.control,
                borderWidth: current || wrong ? border.selected : border.control,
              },
            ]}
          >
            <Txt variant="key" align="center" color={wrong ? colors.danger : colors.ink}>
              {digits(value[i] ?? '')}
            </Txt>
          </View>
        );
      })}
    </View>
  );
}

const styles = StyleSheet.create({
  // Numbers read left to right in Arabic too, so the pad and the boxes never flip.
  pad: { direction: 'ltr', gap: seam, borderTopWidth: seam, borderBottomWidth: seam },
  row: { flexDirection: 'row', gap: seam },
  key: { flex: 1, alignItems: 'center', justifyContent: 'center', borderRadius: radius.key },
  boxes: { direction: 'ltr', flexDirection: 'row', gap: space.sm },
  box: {
    flex: 1,
    minHeight: 64,
    alignItems: 'center',
    justifyContent: 'center',
    borderRadius: radius.control,
  },
});
