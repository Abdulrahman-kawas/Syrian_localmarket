import type { ReactNode } from 'react';
import { StyleSheet, View } from 'react-native';
import { useTheme } from '@/theme/ThemeProvider';
import { border, radius, size, space } from '@/theme/tokens';
import { Icon } from './Icon';
import { Press } from './Press';
import { Txt } from './Txt';

interface OptionButtonProps {
  label: string;
  on: boolean;
  role: 'radio' | 'checkbox';
  onPress: () => void;
  picture?: ReactNode;
  wide?: boolean;
}

function OptionButton({ label, on, role, onPress, picture, wide }: OptionButtonProps) {
  const { colors, accent } = useTheme();
  return (
    <Press
      role={role}
      aria-checked={on}
      aria-label={label}
      haptic
      onPress={onPress}
      style={[
        styles.option,
        picture ? styles.withPicture : null,
        wide && styles.wide,
        { borderColor: on ? accent : colors.control, backgroundColor: colors.raised },
        on && styles.on,
      ]}
      pressedStyle={{ backgroundColor: colors.pressed }}
    >
      {picture}
      <Txt
        variant={picture ? 'metaBold' : 'bodyBold'}
        color={on ? accent : colors.ink}
        align="center"
        numberOfLines={2}
      >
        {label}
      </Txt>
    </Press>
  );
}

interface OneOfProps<T extends string> {
  label: string;
  options: readonly { value: T; label: string; picture?: ReactNode }[];
  value: T | null;
  onChange: (value: T) => void;
  /** Equal columns instead of wrapping by length. */
  grid?: boolean;
}

/** One answer out of many, each a bordered stone. */
export function OneOf<T extends string>({ label, options, value, onChange, grid }: OneOfProps<T>) {
  return (
    <View role="radiogroup" aria-label={label} style={styles.wrap}>
      {options.map((option) => (
        <OptionButton
          key={option.value}
          role="radio"
          label={option.label}
          picture={option.picture}
          wide={grid}
          on={option.value === value}
          onPress={() => onChange(option.value)}
        />
      ))}
    </View>
  );
}

interface SomeOfProps<T extends string> {
  label: string;
  options: readonly { value: T; label: string }[];
  values: readonly T[];
  onChange: (values: T[]) => void;
}

/** Any number of answers. */
export function SomeOf<T extends string>({ label, options, values, onChange }: SomeOfProps<T>) {
  return (
    <View role="group" aria-label={label} style={styles.wrap}>
      {options.map((option) => {
        const on = values.includes(option.value);
        return (
          <OptionButton
            key={option.value}
            role="checkbox"
            label={option.label}
            on={on}
            onPress={() =>
              onChange(on ? values.filter((v) => v !== option.value) : [...values, option.value])
            }
          />
        );
      })}
    </View>
  );
}

interface ToggleProps {
  label: string;
  hint?: string;
  value: boolean;
  onChange: (value: boolean) => void;
  disabled?: boolean;
}

/** On or off, with a check mark: readable without knowing what a slider means. */
export function Toggle({ label, hint, value, onChange, disabled }: ToggleProps) {
  const { colors, accent } = useTheme();
  return (
    <Press
      role="switch"
      aria-checked={value}
      aria-disabled={disabled}
      aria-label={hint ? `${label}. ${hint}` : label}
      disabled={disabled}
      haptic
      onPress={() => onChange(!value)}
      style={styles.toggle}
      pressedStyle={{ backgroundColor: colors.pressed }}
    >
      <View
        style={[
          styles.check,
          { borderColor: value ? accent : colors.control, backgroundColor: value ? accent : colors.raised },
        ]}
      >
        {value ? <Icon name="check" size={18} color={colors.ground} /> : null}
      </View>
      <View style={styles.toggleText}>
        <Txt variant="bodyBold">{label}</Txt>
        {hint ? (
          <Txt variant="meta" color={colors.inkSoft}>
            {hint}
          </Txt>
        ) : null}
      </View>
    </Press>
  );
}

const styles = StyleSheet.create({
  wrap: { flexDirection: 'row', flexWrap: 'wrap', gap: space.sm },
  option: {
    minHeight: size.touch,
    minWidth: size.touch,
    paddingHorizontal: space.md,
    alignItems: 'center',
    justifyContent: 'center',
    borderWidth: border.control,
    borderRadius: radius.control,
  },
  withPicture: {
    paddingHorizontal: space.xs,
    paddingVertical: space.sm,
    gap: space.xs,
    justifyContent: 'flex-start',
  },
  wide: { flexBasis: '30%', flexGrow: 1 },
  // Thicker edge inwards: nothing moves when the choice changes.
  on: { borderWidth: border.selected, paddingHorizontal: space.md + border.control - border.selected },
  toggle: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: space.md,
    minHeight: size.touch,
    paddingVertical: space.xs,
  },
  check: {
    width: 28,
    height: 28,
    borderWidth: border.control,
    borderRadius: radius.control,
    alignItems: 'center',
    justifyContent: 'center',
  },
  toggleText: { flex: 1 },
});
