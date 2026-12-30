import { StyleSheet } from 'react-native';
import { useI18n } from '@/i18n';
import { parts } from '@/looks/parts';
import { useTheme } from '@/theme/ThemeProvider';
import { border, radius, size, space } from '@/theme/tokens';
import { Icon } from './Icon';
import type { IconName } from './icons';
import { Press } from './Press';
import { Txt } from './Txt';

interface ButtonProps {
  label: string;
  onPress: () => void;
  /** Second line, e.g. "kept for you until 9:15". Primary only. */
  note?: string;
  icon?: IconName;
  /** primary: the one main act of a screen. quiet: a text link. */
  kind?: 'primary' | 'secondary' | 'danger' | 'quiet';
  disabled?: boolean;
  busy?: boolean;
  /** As high as a primary button, for two answers side by side. */
  tall?: boolean;
  /** Only on the button that reserves food. */
  reserves?: boolean;
}

export function Button({
  label,
  note,
  icon,
  kind = 'primary',
  disabled,
  busy,
  tall,
  reserves,
  onPress,
}: ButtonProps) {
  const { colors, accent } = useTheme();
  const { t } = useI18n();
  const off = Boolean(disabled || busy);
  const text = busy ? t('control.working') : label;
  if (kind === 'primary') {
    return (
      <parts.MainButton
        label={text}
        note={busy ? undefined : note}
        icon={icon}
        spoken={note ? `${text}. ${note}` : text}
        off={off}
        busy={Boolean(busy)}
        reserves={reserves}
        onPress={onPress}
      />
    );
  }

  const ink = off
    ? colors.inkSoft
    : kind === 'danger'
      ? colors.danger
      : kind === 'quiet'
        ? accent
        : colors.ink;
  return (
    <Press
      onPress={onPress}
      disabled={off}
      aria-label={text}
      aria-disabled={off}
      aria-busy={Boolean(busy)}
      style={[
        styles.outline,
        tall && styles.tall,
        kind !== 'quiet' && {
          borderWidth: border.control,
          borderColor: off ? colors.line : kind === 'danger' ? colors.danger : colors.control,
          backgroundColor: colors.raised,
        },
      ]}
      pressedStyle={{ backgroundColor: colors.pressed }}
    >
      {icon ? <Icon name={icon} color={ink} size={20} /> : null}
      <Txt
        variant="heading"
        color={ink}
        align="center"
        numberOfLines={2}
        style={[styles.shrink, kind === 'quiet' && styles.link]}
      >
        {text}
      </Txt>
    </Press>
  );
}

const styles = StyleSheet.create({
  outline: {
    minHeight: size.touch + 2,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: space.sm,
    paddingHorizontal: space.lg,
    borderRadius: radius.control,
  },
  tall: { minHeight: size.button },
  link: { textDecorationLine: 'underline' },
  shrink: { flexShrink: 1 },
});
