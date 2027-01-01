import { router } from 'expo-router';
import { ApiError } from '@/api/client';
import { useI18n } from '@/i18n';
import { errorText } from '@/i18n/errors';
import { serverNow } from '@/lib/clock';
import { Banner } from './Banner';

/** Whatever a request answered, in one sentence. Renders nothing while all is well. */
export function ErrorNote({ error }: { error: unknown }) {
  const i18n = useI18n();
  if (!error) return null;
  // The one refusal that somebody can do something about elsewhere.
  const shop =
    error instanceof ApiError && error.code === 'VERIFICATION_REQUIRED' ? error.details.provider_id : null;
  return (
    <Banner
      kind="error"
      text={errorText(i18n, error, serverNow())}
      action={
        typeof shop === 'string'
          ? {
              label: i18n.t('verify.ask'),
              onPress: () => router.push({ pathname: '/provider/[id]/verify', params: { id: shop } }),
            }
          : undefined
      }
    />
  );
}
