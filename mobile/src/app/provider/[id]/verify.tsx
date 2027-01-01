import { useMutation } from '@tanstack/react-query';
import { router, useLocalSearchParams } from 'expo-router';
import { useState } from 'react';
import { queryClient } from '@/api/cache';
import { api } from '@/api/endpoints';
import { useProvider, useVerifications } from '@/api/queries';
import type { Image, Provider } from '@/api/types';
import { Banner } from '@/components/Banner';
import { Button } from '@/components/Button';
import { ErrorNote } from '@/components/ErrorNote';
import { Field } from '@/components/Field';
import { Group } from '@/components/Group';
import { Loading } from '@/components/Loading';
import { PhotoPicker } from '@/components/PhotoPicker';
import { Screen } from '@/components/Screen';
import { Txt } from '@/components/Txt';
import { useI18n } from '@/i18n';
import { serverNow } from '@/lib/clock';
import { lastRequest, standingOf } from '@/lib/standing';
import { GovernorateScope } from '@/theme/ThemeProvider';

const MAX_PHOTOS = 4;

/** Where a shop stands with being checked, and the request for it. Also where a stopped shop learns why. */
export default function VerifyShopScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const { t } = useI18n();
  const shop = useProvider(id);
  if (!shop.data) {
    return (
      <Screen flush title={t('verify.title')}>
        <Loading error={shop.error} onRetry={() => void shop.refetch()} />
      </Screen>
    );
  }
  return (
    <GovernorateScope code={shop.data.governorate}>
      <Verify shop={shop.data} />
    </GovernorateScope>
  );
}

function Verify({ shop }: { shop: Provider }) {
  const { t, count } = useI18n();
  const standing = standingOf(shop, serverNow());
  const last = lastRequest(useVerifications().data, shop.id);
  const [photos, setPhotos] = useState<Image[]>([]);
  const [register, setRegister] = useState('');
  const [note, setNote] = useState('');
  const [checked, setChecked] = useState(false);
  const send = useMutation({
    mutationFn: () =>
      api.askVerification({
        provider_id: shop.id,
        register_no: register.trim() || undefined,
        note: note.trim() || undefined,
        media_ids: photos.map((photo) => photo.id),
      }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['verifications'] });
      void queryClient.invalidateQueries({ queryKey: ['provider', shop.id] });
    },
  });

  const { state } = standing;
  const sent = state === 'pending' || send.isSuccess;
  const form = shop.my_role === 'owner' && state !== 'verified' && !sent && shop.phone !== null;
  return (
    <Screen
      title={t('verify.title')}
      dock={
        form ? (
          <>
            <ErrorNote error={send.error} />
            <Button
              icon="shield"
              label={t('verify.send')}
              busy={send.isPending}
              onPress={() => {
                setChecked(true);
                if (photos.length > 0) send.mutate();
              }}
            />
          </>
        ) : undefined
      }
    >
      <Txt variant="heading">{shop.name ?? ''}</Txt>
      {state === 'verified' ? (
        <Banner kind="ok" text={t('verify.verified')} />
      ) : sent ? (
        <Banner kind="ok" text={t('verify.pending')} />
      ) : (
        <>
          {state === 'stopped' ? (
            <>
              <Banner kind="urgent" text={t('verify.stopped.title')} />
              <Txt>{t('verify.stopped.body')}</Txt>
            </>
          ) : (
            <>
              <Txt>{t('verify.why')}</Txt>
              {standing.state === 'open' && standing.daysLeft !== null ? (
                <Txt variant="bodyBold">{count('verify.daysLeft', standing.daysLeft)}</Txt>
              ) : null}
            </>
          )}
          {last?.state === 'rejected' ? (
            <Banner kind="urgent" text={t('verify.refused', { reason: last.reason ?? '' })} />
          ) : null}
          {shop.my_role !== 'owner' ? (
            <Txt>{t('verify.staff')}</Txt>
          ) : shop.phone === null ? (
            <>
              <Txt variant="bodyBold">{t('verify.phone')}</Txt>
              <Button
                icon="phone"
                label={t('verify.phoneAdd')}
                onPress={() => router.push({ pathname: '/provider/[id]/edit', params: { id: shop.id } })}
              />
            </>
          ) : (
            <>
              <Group
                title={t('verify.photo')}
                error={checked && photos.length === 0 ? t('invalid.photo') : undefined}
              >
                <Banner icon="camera" text={t('verify.noPapers')} />
                <PhotoPicker photos={photos} max={MAX_PHOTOS} onChange={setPhotos} />
              </Group>
              <Field
                label={t('common.optional', { label: t('verify.register') })}
                hint={t('verify.registerHint')}
                value={register}
                onChangeText={setRegister}
                maxLength={40}
              />
              <Field
                multiline
                label={t('common.optional', { label: t('verify.note') })}
                value={note}
                onChangeText={setNote}
                maxLength={500}
              />
            </>
          )}
        </>
      )}
    </Screen>
  );
}
