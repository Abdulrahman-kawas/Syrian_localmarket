import { router } from 'expo-router';
import type { ReactNode } from 'react';
import { KeyboardAvoidingView, Platform, RefreshControl, ScrollView, StyleSheet, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { useI18n } from '@/i18n';
import { usePageTitle } from '@/lib/usePageTitle';
import { parts } from '@/looks/parts';
import { useTheme } from '@/theme/ThemeProvider';
import { border, elevation, space } from '@/theme/tokens';
import { COLUMN, useWide } from '@/theme/wide';

export const goBack = () => (router.canGoBack() ? router.back() : router.replace('/'));

interface ScreenProps {
  title: string;
  /** Tabs have nothing to go back to. */
  root?: boolean;
  /** Steps inside one screen go back one by one before the screen itself closes. */
  onBack?: () => void;
  action?: ReactNode;
  /** Stays at the bottom, above the keyboard. */
  dock?: ReactNode;
  /** Lists bring their own scrolling. */
  scroll?: boolean;
  /** Children draw to the column's edges. */
  flush?: boolean;
  /** On a wide window, too, this screen takes all of it: a map does. */
  wall?: boolean;
  onRefresh?: () => void;
  refreshing?: boolean;
  children: ReactNode;
}

export function Screen({
  title,
  root,
  onBack = goBack,
  action,
  dock,
  scroll = true,
  flush,
  wall,
  onRefresh,
  refreshing = false,
  children,
}: ScreenProps) {
  const { colors, accent } = useTheme();
  const { t } = useI18n();
  const { bottom } = useSafeAreaInsets();
  usePageTitle(title);
  const end = dock || root ? 0 : bottom;
  const wide = useWide() && !wall;
  const column = wide ? styles.column : null;
  return (
    <KeyboardAvoidingView
      behavior={Platform.OS === 'ios' ? 'padding' : undefined}
      style={[styles.fill, { backgroundColor: colors.ground }]}
    >
      <parts.ScreenHeader
        title={title}
        back={root ? undefined : { label: t('nav.back'), onPress: onBack }}
        action={action}
        column={wide ? COLUMN : undefined}
      />
      {scroll ? (
        <ScrollView
          style={styles.fill}
          keyboardShouldPersistTaps="handled"
          contentContainerStyle={[column, flush ? null : styles.body, { paddingBottom: end + space.xxl }]}
          refreshControl={
            onRefresh ? (
              <RefreshControl
                refreshing={refreshing}
                onRefresh={onRefresh}
                tintColor={accent}
                colors={[accent]}
              />
            ) : undefined
          }
        >
          {children}
        </ScrollView>
      ) : (
        <View style={[styles.fill, column]}>{children}</View>
      )}
      {dock ? (
        <View
          style={[
            styles.dock,
            elevation.dock,
            {
              backgroundColor: colors.raised,
              borderColor: colors.line,
              paddingBottom: space.md + (root ? 0 : bottom),
            },
          ]}
        >
          <View style={[styles.docked, column, wide && styles.inset]}>{dock}</View>
        </View>
      ) : null}
    </KeyboardAvoidingView>
  );
}

const styles = StyleSheet.create({
  fill: { flex: 1 },
  body: { paddingHorizontal: space.gutter, paddingTop: space.lg, gap: space.lg },
  dock: { paddingHorizontal: space.gutter, paddingTop: space.md, borderTopWidth: border.dock },
  docked: { gap: space.sm },
  column: { width: '100%', maxWidth: COLUMN, alignSelf: 'center' },
  inset: { maxWidth: COLUMN - space.gutter * 2 },
});
