import { ApiError } from '@/api/client';
import type { I18n } from '.';
import { ar } from './ar';
import type { StringKey } from './types';

type ErrorKey = Extract<StringKey, `error.${string}`>;
const known = (code: string): code is string => `error.${code}` in ar;

/** What went wrong, in the user's language, from the API's code. The server's own message is never shown. */
export function errorText(i18n: I18n, error: unknown, now = new Date()): string {
  if (!(error instanceof ApiError)) return i18n.t('error.UNKNOWN');
  const key = (known(error.code) ? `error.${error.code}` : 'error.UNKNOWN') as ErrorKey;
  const values: Record<string, string | number> = {};
  for (const [name, value] of Object.entries(error.details)) {
    if (typeof value === 'number') values[name] = value;
  }
  // FREE_PAUSED names a day; the others name an hour.
  const at = error.details.until ?? error.details.available_at ?? error.details.locked_until;
  if (typeof at === 'string') {
    const paused = error.code === 'FREE_PAUSED' || error.code === 'HOME_CLAIMS_PAUSED';
    values.until = paused ? i18n.moment(new Date(at), now) : i18n.until(new Date(at), now);
  }
  return i18n.t(key, values);
}
