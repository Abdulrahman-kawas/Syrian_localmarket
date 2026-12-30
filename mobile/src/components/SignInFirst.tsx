import { router } from 'expo-router';
import { useI18n, type StringKey } from '@/i18n';
import { Empty } from './Empty';

/** What a tab shows to someone without an account: why it needs one, and the way in. */
export function SignInFirst({ title, body, next }: { title: StringKey; body: StringKey; next: string }) {
  const { t } = useI18n();
  return (
    <Empty
      title={t(title)}
      body={t(body)}
      action={{
        label: t('action.signIn'),
        onPress: () => router.push({ pathname: '/auth/sign-in', params: { next } }),
      }}
    />
  );
}
