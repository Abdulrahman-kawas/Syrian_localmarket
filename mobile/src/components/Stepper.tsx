import { StyleSheet, View } from 'react-native';
import { useI18n } from '@/i18n';
import { useTheme } from '@/theme/ThemeProvider';
import { border, radius, size } from '@/theme/tokens';
import { Icon } from './Icon';
import { Press } from './Press';
import { Txt } from './Txt';

interface StepperProps {
  label: string;
  value: number;
  min?: number;
  max: number;
  onChange: (value: number) => void;
}

export function Stepper({ label, value, min = 1, max, onChange }: StepperProps) {
  const { colors } = useTheme();
  const { t, number } = useI18n();
  const step = (by: -1 | 1) => {
    const next = value + by;
    const blocked = next < min || next > max;
    const name = by > 0 ? 'plus' : 'minus';
    return (
      <Press
        aria-label={t(by > 0 ? 'control.more' : 'control.less')}
        aria-disabled={blocked}
        disabled={blocked}
        haptic
        onPress={() => onChange(next)}
        style={styles.step}
        pressedStyle={{ backgroundColor: colors.pressed }}
      >
        <Icon name={name} color={blocked ? colors.line : colors.ink} />
      </Press>
    );
  };
  return (
    <View
      role="group"
      aria-label={label}
      style={[styles.box, { borderColor: colors.control, backgroundColor: colors.raised }]}
    >
      {step(-1)}
      <Txt variant="price" align="center" aria-live="polite" style={styles.value}>
        {number(value)}
      </Txt>
      {step(1)}
    </View>
  );
}

const styles = StyleSheet.create({
  box: {
    height: size.button,
    flexDirection: 'row',
    alignItems: 'stretch',
    borderWidth: border.control,
    borderRadius: radius.control,
    overflow: 'hidden',
  },
  step: { width: size.touch, alignItems: 'center', justifyContent: 'center' },
  value: { minWidth: 34, alignSelf: 'center' },
});
