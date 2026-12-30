import { useMutation } from '@tanstack/react-query';
import { useLocalSearchParams } from 'expo-router';
import { useState } from 'react';
import { api } from '@/api/endpoints';
import { useClaim, useListing } from '@/api/queries';
import type { ClaimReportKind, Image, ListingReportKind } from '@/api/types';
import { Banner } from '@/components/Banner';
import { Button } from '@/components/Button';
import { ErrorNote } from '@/components/ErrorNote';
import { Field } from '@/components/Field';
import { Group } from '@/components/Group';
import { OneOf } from '@/components/Options';
import { PhotoPicker } from '@/components/PhotoPicker';
import { goBack, Screen } from '@/components/Screen';
import { Txt } from '@/components/Txt';
import { useI18n } from '@/i18n';
import { isHome } from '@/lib/describe';

type Kind = ClaimReportKind | ListingReportKind;
const ABOUT_FOOD: Kind[] = [
  'ill',
  'smell',
  'mould',
  'not_as_described',
  'wrong_person',
  'behaviour',
  'other',
];
const ABOUT_RECEIVER: Kind[] = ['wrong_person', 'behaviour', 'other'];
const ABOUT_LISTING: Kind[] = ['not_food', 'not_as_described', 'fake_business', 'behaviour', 'other'];
const MAX_PHOTOS = 3;

/** Something went wrong with a pickup, or an offer should not be here. */
export default function ReportScreen() {
  const { claim: claimId = '', listing: listingId = '' } = useLocalSearchParams<{
    claim?: string;
    listing?: string;
  }>();
  const { t } = useI18n();
  const claim = useClaim(claimId).data;
  const listing = useListing(listingId).data;
  const [kind, setKind] = useState<Kind | null>(null);
  const [note, setNote] = useState('');
  const [photos, setPhotos] = useState<Image[]>([]);
  const kinds = listingId
    ? ABOUT_LISTING.filter(
        (value) => value !== 'fake_business' || (listing && !isHome(listing.provider.kind)),
      )
    : claim?.role === 'giver'
      ? ABOUT_RECEIVER
      : ABOUT_FOOD;
  const title = claim?.listing.title ?? listing?.title;
  const send = useMutation({
    mutationFn: (chosen: Kind) => {
      const text = note.trim() || undefined;
      return listingId
        ? api.reportListing(listingId, chosen as ListingReportKind, text)
        : api.reportClaim(
            claimId,
            chosen as ClaimReportKind,
            text,
            photos.map((photo) => photo.id),
          );
    },
  });

  if (send.isSuccess) {
    return (
      <Screen title={t('report.title')}>
        <Banner kind="ok" text={t('report.sent')} />
        {kind === 'ill' ? <Txt>{t('report.ill.body')}</Txt> : null}
        <Button label={t('action.close')} onPress={goBack} />
      </Screen>
    );
  }
  return (
    <Screen
      title={t(listingId ? 'report.listingTitle' : 'report.title')}
      dock={
        <>
          <ErrorNote error={send.error} />
          <Button
            icon="shield"
            label={t('report.send')}
            disabled={kind === null}
            busy={send.isPending}
            onPress={() => kind && send.mutate(kind)}
          />
        </>
      }
    >
      {title ? <Txt variant="heading">{title}</Txt> : null}
      <OneOf
        label={t('report.title')}
        value={kind}
        onChange={setKind}
        options={kinds.map((value) => ({ value, label: t(`report.kind.${value}`) }))}
      />
      {kind === 'ill' ? <Banner kind="error" text={t('report.ill.body')} /> : null}
      <Field
        multiline
        label={t('common.optional', { label: t('report.note') })}
        value={note}
        onChangeText={setNote}
        maxLength={1000}
      />
      {listingId ? null : (
        <Group title={t('report.addPhoto')}>
          <PhotoPicker photos={photos} max={MAX_PHOTOS} onChange={setPhotos} />
        </Group>
      )}
    </Screen>
  );
}
