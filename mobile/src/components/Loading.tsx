import { usePathname } from 'expo-router';
import { ActivityIndicator, StyleSheet, View } from 'react-native';
import { ApiError } from '@/api/client';
import { useI18n } from '@/i18n';
import { useTheme } from '@/theme/ThemeProvider';
import { space } from '@/theme/tokens';
import { Button } from './Button';
import { ErrorNote } from './ErrorNote';
import { SignInFirst } from './SignInFirst';
import { Txt } from './Txt';

interface LoadingProps {
  error?: unknown;
  onRetry?: () => void;
  text?: string;
}

/** A screen that has nothing to show yet: working, or failed with a way to try again. */
export function Loading({ error, onRetry, text }: LoadingProps) {
  const { colors, accent } = useTheme();
  const { t } = useI18n();
  if (error instanceof ApiError && error.code === 'UNAUTHORIZED') return <SignInAgain />;
  return (
    <View style={styles.box}>
      {error ? (
        <>
          <ErrorNote error={error} />
          {onRetry ? <Button kind="secondary" label={t('action.retry')} onPress={onRetry} /> : null}
        </>
      ) : (
        <View style={styles.working} aria-busy aria-label={text ?? t('control.working')}>
          <ActivityIndicator color={accent} />
          <Txt color={colors.inkSoft}>{text ?? t('control.working')}</Txt>
        </View>
      )}
    </View>
  );
}

/** A page for members, opened from a link or after the session ended. */
function SignInAgain() {
  return <SignInFirst title="auth.login" body="auth.needed" next={usePathname()} />;
}

const styles = StyleSheet.create({
  box: { padding: space.gutter, gap: space.md },
  working: {
    flexDirection: 'row',
    gap: space.md,
    alignItems: 'center',
    justifyContent: 'center',
    padding: space.xl,
  },
});
