import { StyleSheet, View } from 'react-native';
import { useTheme } from '@/theme/ThemeProvider';
import { radius, size, space } from '@/theme/tokens';
import { Icon } from './Icon';
import type { IconName } from './icons';
import { Press } from './Press';
import { Txt } from './Txt';

interface BannerProps {
  text: string;
  kind?: 'info' | 'ok' | 'urgent' | 'error';
  icon?: IconName;
  /** What to do about it, when there is something to do. */
  action?: { label: string; onPress: () => void };
}

/** One sentence that matters now, on a raised stone with a coloured edge. */
export function Banner({ text, kind = 'info', icon, action }: BannerProps) {
  const { colors } = useTheme();
  const color = { info: colors.ink, ok: colors.ok, urgent: colors.urgent, error: colors.danger }[kind];
  const name =
    icon ??
    { info: 'shield' as const, ok: 'check' as const, urgent: 'alert' as const, error: 'alert' as const }[
      kind
    ];
  return (
    <View
      role={kind === 'error' ? 'alert' : undefined}
      aria-live="polite"
      style={[styles.banner, { backgroundColor: colors.raised, borderColor: color }]}
    >
      <Icon name={name} size={20} color={color} />
      <Txt variant="bodyBold" color={color} style={styles.text}>
        {text}
      </Txt>
      {action ? (
        <Press
          onPress={action.onPress}
          style={styles.action}
          pressedStyle={{ backgroundColor: colors.pressed }}
        >
          <Txt variant="bodyBold" style={styles.link}>
            {action.label}
          </Txt>
        </Press>
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  banner: {
    flexDirection: 'row',
    gap: space.sm,
    alignItems: 'center',
    padding: space.md,
    borderStartWidth: 4,
    borderRadius: radius.control,
  },
  text: { flex: 1 },
  action: { minHeight: size.touch, justifyContent: 'center', paddingHorizontal: space.xs },
  link: { textDecorationLine: 'underline' },
});
