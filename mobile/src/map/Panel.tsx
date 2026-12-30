import type { ReactNode } from 'react';
import { ScrollView, StyleSheet, View } from 'react-native';
import { Icon } from '@/components/Icon';
import { Press } from '@/components/Press';
import { Txt } from '@/components/Txt';
import { useI18n } from '@/i18n';
import { parts } from '@/looks/parts';
import { useTheme } from '@/theme/ThemeProvider';
import { elevation, radius, size, space } from '@/theme/tokens';

interface PanelProps {
  title: string;
  /** What is worth knowing at once, beside the mark of a checked shop. */
  line: string;
  verified?: boolean;
  onClose: () => void;
  /** As high as its content instead of nearly half the page. */
  short?: boolean;
  children: ReactNode;
}

/** What was pressed on the map. Under it, not over it, so that the pin stays in sight. */
export function Panel({ title, line, verified, onClose, short, children }: PanelProps) {
  const { t } = useI18n();
  const { colors } = useTheme();
  return (
    <View
      role="region"
      aria-label={title}
      style={[
        styles.panel,
        short ? styles.short : styles.tall,
        elevation.sheet,
        { backgroundColor: colors.ground },
      ]}
    >
      <parts.Edge />
      <View style={styles.head}>
        <View style={styles.title}>
          <Txt variant="heading" role="heading" numberOfLines={1}>
            {title}
          </Txt>
          <View style={styles.line}>
            {verified ? <parts.TrustMark kind="verified" /> : null}
            <Txt variant="meta" color={colors.inkSoft} style={styles.words}>
              {line}
            </Txt>
          </View>
        </View>
        <Press
          aria-label={t('action.close')}
          onPress={onClose}
          style={styles.close}
          pressedStyle={{ backgroundColor: colors.pressed }}
        >
          <Icon name="close" size={22} />
        </Press>
      </View>
      <ScrollView style={short ? styles.fit : undefined}>{children}</ScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  panel: {
    borderTopStartRadius: radius.sheet,
    borderTopEndRadius: radius.sheet,
    overflow: 'hidden',
  },
  tall: { height: '46%' },
  short: { maxHeight: '46%' },
  fit: { flexGrow: 0 },
  head: { flexDirection: 'row', alignItems: 'center', paddingStart: space.gutter },
  title: { flex: 1, paddingVertical: space.sm },
  line: { flexDirection: 'row', alignItems: 'center', gap: space.xs },
  words: { flexShrink: 1 },
  close: { width: size.touch, height: size.touch, alignItems: 'center', justifyContent: 'center' },
});
