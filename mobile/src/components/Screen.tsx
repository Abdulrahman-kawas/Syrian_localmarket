import { router } from 'expo-router';
import type { ReactNode } from 'react';
import { KeyboardAvoidingView, Platform, RefreshControl, ScrollView, StyleSheet, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { useI18n } from '@/i18n';
import { parts } from '@/looks/parts';
import { useTheme } from '@/theme/ThemeProvider';
import { border, elevation, space } from '@/theme/tokens';

export const goBack = () => (router.canGoBack() ? router.back() : router.replace('/'));

interface ScreenProps {
  title: string;
  /** Tabs have nothing to go back to. */
  root?: boolean;
  action?: ReactNode;
  /** Stays at the bottom, above the keyboard. */
  dock?: ReactNode;
  /** Lists bring their own scrolling. */
  scroll?: boolean;
  /** Children draw to the screen's edges. */
  flush?: boolean;
  onRefresh?: () => void;
  refreshing?: boolean;
  children: ReactNode;
}

export function Screen({
  title,
  root,
  action,
  dock,
  scroll = true,
  flush,
  onRefresh,
  refreshing = false,
  children,
}: ScreenProps) {
  const { colors, accent } = useTheme();
  const { t } = useI18n();
  const { bottom } = useSafeAreaInsets();
  const end = dock || root ? 0 : bottom;
  return (
    <KeyboardAvoidingView
      behavior={Platform.OS === 'ios' ? 'padding' : undefined}
      style={[styles.fill, { backgroundColor: colors.ground }]}
    >
      <parts.ScreenHeader
        title={title}
        back={root ? undefined : { label: t('nav.back'), onPress: goBack }}
        action={action}
      />
      {scroll ? (
        <ScrollView
          style={styles.fill}
          keyboardShouldPersistTaps="handled"
          contentContainerStyle={[flush ? null : styles.body, { paddingBottom: end + space.xxl }]}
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
        <View style={styles.fill}>{children}</View>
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
          {dock}
        </View>
      ) : null}
    </KeyboardAvoidingView>
  );
}

const styles = StyleSheet.create({
  fill: { flex: 1 },
  body: { paddingHorizontal: space.gutter, paddingTop: space.lg, gap: space.lg },
  dock: { paddingHorizontal: space.gutter, paddingTop: space.md, borderTopWidth: border.dock, gap: space.sm },
});
