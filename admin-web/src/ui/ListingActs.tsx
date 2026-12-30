import { api, type ListingAction } from '../api/endpoints';
import type { ListingStatus, Uuid } from '../api/types';
import { useI18n } from '../i18n';
import { Act } from './Act';

/** What an admin can do to an offer in its present state; the rest is not shown. */
export function ListingActs({
  id,
  status,
  takers = false,
}: {
  id: Uuid;
  status: ListingStatus;
  takers?: boolean;
}) {
  const { t } = useI18n();
  const actions: ListingAction[] = [
    ...(status === 'frozen' ? (['unfreeze'] as const) : status === 'withdrawn' ? [] : (['freeze'] as const)),
    ...(status === 'hidden'
      ? (['unhide'] as const)
      : status === 'frozen' || status === 'withdrawn'
        ? []
        : (['hide'] as const)),
  ];
  const told = (answer: unknown) => t('act.notified', { n: (answer as { notified: number }).notified });
  return (
    <div className="row">
      {actions.map((action) => (
        <Act
          // The same button before and after, so that "done" stays in sight when it turns into its opposite.
          key={action === 'freeze' || action === 'unfreeze' ? 'stop' : 'sight'}
          label={`act.${action}`}
          body={`act.${action}.body`}
          danger={action === 'freeze'}
          fields="reason"
          run={({ reason }) => api.actOnListing(id, action, reason)}
        />
      ))}
      {takers ? (
        <>
          <Act
            label="act.warn"
            body="act.warn.body"
            danger
            fields="notes"
            run={({ note_ar, note_en }) =>
              api.notifyTakers(id, { kind: 'food_warning', ...notes(note_ar, note_en) })
            }
            said={told}
          />
          <Act
            label="act.clear"
            body="act.clear.body"
            fields="notes"
            run={({ note_ar, note_en }) =>
              api.notifyTakers(id, { kind: 'food_clear', ...notes(note_ar, note_en) })
            }
            said={told}
          />
        </>
      ) : null}
    </div>
  );
}
const notes = (ar: string, en: string) => ({ ...(ar && { note_ar: ar }), ...(en && { note_en: en }) });
