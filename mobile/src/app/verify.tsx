import { useMutation } from '@tanstack/react-query';
import { useState } from 'react';
import { queryClient } from '@/api/cache';
import { api } from '@/api/endpoints';
import { useMe, useVerifications } from '@/api/queries';
import { Banner } from '@/components/Banner';
import { Button } from '@/components/Button';
import { ErrorNote } from '@/components/ErrorNote';
import { Field } from '@/components/Field';
import { Loading } from '@/components/Loading';
import { Screen } from '@/components/Screen';
import { SignInFirst } from '@/components/SignInFirst';
import { Txt } from '@/components/Txt';
import { useI18n } from '@/i18n';
import { lastRequest } from '@/lib/standing';
import { useUser } from '@/state/session';

/** A person asks to be checked. Never needed, and never with pictures of papers. */
export default function VerifyMeScreen() {
  const { t } = useI18n();
  const user = useUser();
  if (user) return <VerifyMe />;
  return (
    <Screen flush title={t('verify.person.title')}>
      <SignInFirst title="verify.person.title" body="me.signedOut" next="/verify" />
    </Screen>
  );
}

function VerifyMe() {
  const { t } = useI18n();
  const stored = useUser();
  const me = useMe().data ?? stored;
  const requests = useVerifications();
  const last = lastRequest(requests.data, null);
  const [note, setNote] = useState('');
  const send = useMutation({
    mutationFn: () => api.askVerification({ note: note.trim() || undefined }),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ['verifications'] }),
  });
  const verified = me?.verified ?? false;
  const pending = last?.state === 'pending' || send.isSuccess;
  const open = !verified && !pending && requests.isSuccess;
  return (
    <Screen
      title={t('verify.person.title')}
      dock={
        open ? (
          <>
            <ErrorNote error={send.error} />
            <Button
              icon="shield"
              label={t('verify.send')}
              busy={send.isPending}
              onPress={() => send.mutate()}
            />
          </>
        ) : undefined
      }
    >
      {verified ? (
        <Banner kind="ok" text={t('verify.person.verified')} />
      ) : pending ? (
        <Banner kind="ok" text={t('verify.person.pending')} />
      ) : open ? (
        <>
          <Txt>{t('verify.person.why')}</Txt>
          <Txt variant="bodyBold">{t('verify.person.noPapers')}</Txt>
          {last?.state === 'rejected' ? (
            <Banner kind="urgent" text={t('verify.refused', { reason: last.reason ?? '' })} />
          ) : null}
          <Field
            multiline
            label={t('common.optional', { label: t('verify.person.note') })}
            value={note}
            onChangeText={setNote}
            maxLength={500}
          />
        </>
      ) : (
        <Loading error={requests.error} onRetry={() => void requests.refetch()} />
      )}
    </Screen>
  );
}
