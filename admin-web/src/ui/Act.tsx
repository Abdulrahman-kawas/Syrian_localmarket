import { useMutation, useQueryClient } from '@tanstack/react-query';
import { useEffect, useId, useRef, useState } from 'react';
import { useI18n, type StringKey } from '../i18n';

interface ActProps {
  label: StringKey;
  body: StringKey;
  danger?: boolean;
  /** The reason goes to the log. `notes`: two texts that go to people instead. */
  fields: 'reason' | 'notes';
  run: (values: { reason: string; note_ar: string; note_en: string }) => Promise<unknown>;
  /** What to say afterwards; by default "done". */
  said?: (answer: unknown) => string;
}

/** A button that explains what will happen and asks for a reason before it does anything. */
export function Act({ label, body, danger, fields, run, said }: ActProps) {
  const { t, error } = useI18n();
  const [open, setOpen] = useState(false);
  const [message, setMessage] = useState('');
  const dialog = useRef<HTMLDialogElement>(null);
  const title = useId();
  const queries = useQueryClient();
  const act = useMutation({
    mutationFn: run,
    onSuccess: async (answer) => {
      setOpen(false);
      setMessage(said ? said(answer) : t('act.done'));
      await queries.invalidateQueries();
    },
  });
  useEffect(() => {
    if (open) dialog.current?.showModal();
    else dialog.current?.close();
  }, [open]);
  return (
    <>
      <button
        type="button"
        className={danger ? 'stop' : undefined}
        onClick={() => {
          act.reset();
          setMessage('');
          setOpen(true);
        }}
      >
        {t(label)}
      </button>
      {message ? (
        <span role="status" className="ok">
          {message}
        </span>
      ) : null}
      <dialog ref={dialog} aria-labelledby={title} onClose={() => setOpen(false)}>
        {open ? (
          <form
            onSubmit={(event) => {
              event.preventDefault();
              const values = new FormData(event.currentTarget);
              const text = (name: string) => String(values.get(name) ?? '').trim();
              act.mutate({ reason: text('reason'), note_ar: text('note_ar'), note_en: text('note_en') });
            }}
          >
            <h2 id={title}>{t(label)}</h2>
            <p>{t(body)}</p>
            {fields === 'reason' ? (
              <label className="field">
                {t('act.reason')}
                <textarea name="reason" required minLength={2} maxLength={500} />
              </label>
            ) : (
              <>
                <label className="field">
                  {t('act.noteAr')}
                  <textarea name="note_ar" dir="rtl" lang="ar" maxLength={300} />
                </label>
                <label className="field">
                  {t('act.noteEn')}
                  <textarea name="note_en" dir="ltr" lang="en" maxLength={300} />
                </label>
              </>
            )}
            {act.error ? (
              <p role="alert" className="note danger">
                {error(act.error)}
              </p>
            ) : null}
            <div className="row">
              <button type="submit" className={danger ? 'stop' : 'main'} disabled={act.isPending}>
                {t(act.isPending ? 'common.loading' : label)}
              </button>
              <button type="button" onClick={() => setOpen(false)}>
                {t('common.cancel')}
              </button>
            </div>
          </form>
        ) : null}
      </dialog>
    </>
  );
}
