import { useI18n } from '@/i18n';
import { errorText } from '@/i18n/errors';
import { serverNow } from '@/lib/clock';
import { Banner } from './Banner';

/** Whatever a request answered, in one sentence. Renders nothing while all is well. */
export function ErrorNote({ error }: { error: unknown }) {
  const i18n = useI18n();
  return error ? <Banner kind="error" text={errorText(i18n, error, serverNow())} /> : null;
}
