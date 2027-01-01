import { ApiError } from '@/api/client';
import type { I18n } from '.';
import { ar } from './ar';
import { damascusDay } from './format';
import type { StringKey } from './types';

type ErrorKey = Extract<StringKey, `error.${string}`>;
const known = (code: string): code is string => `error.${code}` in ar;

/** What went wrong, in the user's language, from the API's code. The server's own message is never shown. */
export function errorText(i18n: I18n, error: unknown, now = new Date()): string {
  if (!(error instanceof ApiError)) return i18n.t('error.UNKNOWN');
  const wait = error.code === 'RATE_LIMITED' ? Number(error.details.retry_after_s) : 0;
  if (wait > 90) {
    return i18n.t('error.RATE_LIMITED.until', {
      until: i18n.moment(new Date(now.getTime() + wait * 1000), now),
    });
  }
  // Some refusals say which rule it was.
  const exact = `${error.code}.${String(error.details.reason)}`;
  const code = known(exact) ? exact : known(error.code) ? error.code : 'UNKNOWN';
  const key = `error.${code}` as ErrorKey;
  const values: Record<string, string | number> = {};
  for (const [name, value] of Object.entries(error.details)) {
    if (typeof value === 'number') values[name] = value;
  }
  // FREE_PAUSED names a day; the others name an hour.
  const at = error.details.until ?? error.details.available_at ?? error.details.locked_until;
  if (typeof at === 'string') {
    const paused = error.code === 'FREE_PAUSED' || error.code === 'HOME_CLAIMS_PAUSED';
    // A month from now is a date, not a day of the week.
    values.until =
      error.code === 'ALIAS_TOO_SOON'
        ? i18n.date(damascusDay(new Date(at)))
        : paused
          ? i18n.moment(new Date(at), now)
          : i18n.until(new Date(at), now);
  }
  return i18n.t(key, values);
}
