import type { ReactNode } from 'react';
import { Modal, Pressable, ScrollView, StyleSheet, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { useI18n } from '@/i18n';
import { useTheme } from '@/theme/ThemeProvider';
import { elevation, radius, size, space } from '@/theme/tokens';
import { COLUMN, useWide } from '@/theme/wide';
import { parts } from '@/looks/parts';
import { Button } from './Button';
import { DirectionRoot } from './DirectionRoot';
import { Icon } from './Icon';
import { Press } from './Press';
import { Txt } from './Txt';

interface SheetProps {
  open: boolean;
  title: string;
  onClose: () => void;
  children: ReactNode;
}

/** Slides over the lower part of a screen for a short choice. Opens at once: no animation to wait for. */
export function Sheet({ open, title, onClose, children }: SheetProps) {
  const { colors } = useTheme();
  const { t } = useI18n();
  const { bottom } = useSafeAreaInsets();
  const wide = useWide();
  return (
    <Modal visible={open} transparent animationType="none" onRequestClose={onClose} statusBarTranslucent>
      <DirectionRoot>
        {/* For fingers. Whoever uses keys or a screen reader has the key in the corner. */}
        <Pressable
          aria-hidden
          tabIndex={-1}
          style={[styles.scrim, { backgroundColor: colors.scrim }]}
          onPress={onClose}
        />
        <View
          aria-modal
          style={[styles.sheet, elevation.sheet, { backgroundColor: colors.ground }, wide && styles.middle]}
        >
          <parts.Edge />
          <View style={styles.head}>
            <Txt variant="heading" role="heading" style={styles.title}>
              {title}
            </Txt>
            <Press
              aria-label={t('action.close')}
              onPress={onClose}
              style={styles.close}
              pressedStyle={{ backgroundColor: colors.pressed }}
            >
              <Icon name="close" size={22} />
            </Press>
          </View>
          <ScrollView
            keyboardShouldPersistTaps="handled"
            contentContainerStyle={[styles.body, { paddingBottom: bottom + space.xl }]}
          >
            {children}
          </ScrollView>
        </View>
      </DirectionRoot>
    </Modal>
  );
}

interface AskProps {
  open: boolean;
  title: string;
  body: string;
  yes: string;
  onYes: () => void;
  onClose: () => void;
  danger?: boolean;
  busy?: boolean;
  disabled?: boolean;
  /** An extra field, for example the reason of a cancellation. */
  children?: ReactNode;
}

/** A question before something that cannot be undone. */
export function Ask({ open, title, body, yes, onYes, onClose, danger, busy, disabled, children }: AskProps) {
  const { t } = useI18n();
  return (
    <Sheet open={open} title={title} onClose={onClose}>
      <Txt>{body}</Txt>
      {children}
      <Button
        kind={danger ? 'danger' : 'secondary'}
        label={yes}
        onPress={onYes}
        busy={busy}
        disabled={disabled}
      />
      <Button kind="quiet" label={t('action.cancel')} onPress={onClose} />
    </Sheet>
  );
}

const styles = StyleSheet.create({
  scrim: { flex: 1, minHeight: 60, opacity: 0.6 },
  sheet: {
    maxHeight: '85%',
    borderTopStartRadius: radius.sheet,
    borderTopEndRadius: radius.sheet,
    overflow: 'hidden',
  },
  middle: { width: '100%', maxWidth: COLUMN, alignSelf: 'center' },
  head: {
    flexDirection: 'row',
    alignItems: 'center',
    paddingStart: space.gutter,
    paddingEnd: space.xs,
    paddingTop: space.sm,
  },
  title: { flex: 1 },
  close: { width: size.touch, height: size.touch, alignItems: 'center', justifyContent: 'center' },
  body: { paddingHorizontal: space.gutter, paddingTop: space.sm, gap: space.md },
});
