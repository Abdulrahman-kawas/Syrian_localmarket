import { useMutation } from '@tanstack/react-query';
import { router, useLocalSearchParams } from 'expo-router';
import { useState } from 'react';
import { StyleSheet, View } from 'react-native';
import { api } from '@/api/endpoints';
import { openedConversation, useClaim, useClaimAction } from '@/api/queries';
import type { Claim } from '@/api/types';
import { Banner } from '@/components/Banner';
import { Button } from '@/components/Button';
import { ErrorNote } from '@/components/ErrorNote';
import { Facts } from '@/components/Facts';
import { Field } from '@/components/Field';
import { FoodPhoto } from '@/components/FoodPhoto';
import { Loading } from '@/components/Loading';
import { Toggle } from '@/components/Options';
import { Receipt } from '@/components/Receipt';
import { Screen } from '@/components/Screen';
import { Ask } from '@/components/Sheet';
import { courseState } from '@/components/timeCourse';
import { TrustLine } from '@/components/TrustLine';
import { Txt } from '@/components/Txt';
import { useI18n } from '@/i18n';
import { addressText } from '@/lib/address';
import { otherSide } from '@/lib/describe';
import { serverNow, toTs } from '@/lib/clock';
import { newId } from '@/lib/ids';
import { callPhone, openDirections } from '@/lib/openOutside';
import { useNow } from '@/lib/useNow';
import { savedKit } from '@/state/kits';
import { useOutbox } from '@/state/outbox';
import { readPosition } from '@/state/position';
import { useUser } from '@/state/session';
import { GovernorateScope, useTheme } from '@/theme/ThemeProvider';
import { parts } from '@/looks/parts';
import { border, radius, space } from '@/theme/tokens';

export default function ClaimScreen() {
  const { id, just } = useLocalSearchParams<{ id: string; just?: string }>();
  const { t } = useI18n();
  const query = useClaim(id);
  const claim = query.data;
  if (!claim) {
    return (
      <Screen flush title={t('claim.title')}>
        <Loading error={query.error} onRetry={() => void query.refetch()} />
      </Screen>
    );
  }
  return (
    <GovernorateScope code={claim.listing.governorate}>
      <Appointment
        claim={claim}
        fresh={just === '1'}
        stale={query.isError}
        refresh={() => void query.refetch()}
        refreshing={query.isRefetching && !query.isFetchedAfterMount}
      />
    </GovernorateScope>
  );
}

interface AppointmentProps {
  claim: Claim;
  fresh: boolean;
  stale: boolean;
  refresh: () => void;
  refreshing: boolean;
}

function Appointment({ claim, fresh, stale, refresh, refreshing }: AppointmentProps) {
  const { t } = useI18n();
  const saved = useOutbox((s) => s.queue.some((event) => event.claim_id === claim.id));
  const answer = useOutbox((s) => s.answers[claim.id]);
  const receiver = claim.role === 'receiver';
  const waiting = claim.state === 'awaiting_giver';
  const reserved = claim.state === 'reserved';
  // While the other side's declaration waits for an answer, that question is the whole screen.
  const finished = claim.state === 'completed' && !claim.handover?.needs_my_confirmation;

  return (
    <Screen
      flush
      title={t('claim.title')}
      onRefresh={refresh}
      refreshing={refreshing}
      dock={dockFor(claim, saved, t)}
    >
      {stale && !saved ? <Banner kind="urgent" icon="offline" text={t('common.offline')} /> : null}
      {saved ? <Banner kind="urgent" icon="offline" text={t('finish.saved')} /> : null}
      {answer &&
      (answer.result === 'downgraded' || answer.result === 'conflict' || answer.result === 'rejected') ? (
        <Banner kind="urgent" text={t(`sync.${answer.result}`)} />
      ) : null}

      {claim.state === 'completed' ? <Receipt claim={claim} fresh={fresh} /> : <Subject claim={claim} />}

      <View style={styles.body}>
        {waiting ? <Waiting claim={claim} /> : null}
        {claim.state === 'cancelled' || claim.state === 'expired' ? (
          <Banner kind="urgent" text={claim.end_reason ? t(`end.${claim.end_reason}`) : t('claim.ended')} />
        ) : null}
        {reserved ? claim.shipping ? <Shipped claim={claim} /> : <Reserved claim={claim} /> : null}
        {reserved || finished ? <Contact claim={claim} /> : null}
        {reserved && receiver && !claim.shipping ? <PickupCode claim={claim} /> : null}
        {reserved && !saved && !claim.shipping ? <OtherWays claim={claim} /> : null}
        {reserved && claim.shipping && !claim.shipping.sent_at ? <Cancel claim={claim} /> : null}
        {waiting && receiver ? <Cancel claim={claim} /> : null}
        {finished ? (
          <Button
            kind="quiet"
            label={t('claim.wrong')}
            onPress={() => router.push({ pathname: '/report', params: { claim: claim.id } })}
          />
        ) : null}
        {finished ? <Block claim={claim} /> : null}
      </View>
    </Screen>
  );
}

function dockFor(claim: Claim, saved: boolean, t: ReturnType<typeof useI18n>['t']) {
  if (saved) return undefined;
  if (claim.handover?.needs_my_confirmation) return <Confirm claim={claim} />;
  if (claim.state === 'awaiting_giver' && claim.role === 'giver') return <AcceptOrDecline claim={claim} />;
  if (claim.state !== 'reserved') return undefined;
  const receiver = claim.role === 'receiver';
  // Nobody stands at the door with a phone to look at.
  if (claim.shipping) return receiver && claim.shipping.sent_at ? <Arrived claim={claim} /> : undefined;
  return (
    <Button
      icon={receiver ? 'keys' : 'give'}
      label={t(receiver ? 'claim.show' : 'claim.finish')}
      note={t(receiver ? 'claim.showNote' : 'claim.finishNote')}
      onPress={() =>
        router.push({
          pathname: receiver ? '/claim/[id]/show' : '/claim/[id]/finish',
          params: { id: claim.id },
        })
      }
    />
  );
}

/** Which food, from whom or for whom, and until when. */
function Subject({ claim }: { claim: Claim }) {
  const i18n = useI18n();
  const { t } = i18n;
  const { colors } = useTheme();
  const now = useNow();
  const { listing } = claim;
  const other = otherSide(claim, i18n);
  const giver = claim.role === 'giver';
  const deadline = claim.state === 'awaiting_giver' ? claim.accept_by : claim.hold_expires_at;
  const from = claim.state === 'awaiting_giver' ? claim.created_at : (claim.accepted_at ?? claim.created_at);
  const live = claim.state === 'awaiting_giver' || claim.state === 'reserved';
  const course = deadline ? courseState(new Date(from), new Date(deadline), now) : null;
  const until = deadline ? i18n.until(new Date(deadline), now) : '';
  const parcel = claim.state === 'reserved' ? claim.shipping : null;
  return (
    <>
      <parts.Row
        index={0}
        photo={<FoodPhoto image={listing.image} category={listing.category} style={styles.subjectPhoto} />}
        onPress={() => router.push({ pathname: '/listing/[id]', params: { id: listing.id } })}
      >
        <Txt variant="heading" numberOfLines={2}>
          {claim.quantity > 1 ? `${i18n.number(claim.quantity)} × ${listing.title}` : listing.title}
        </Txt>
        <Txt color={colors.inkSoft} numberOfLines={1}>
          {giver ? t('claim.reserved.giver', { name: other }) : t('claim.from', { name: other })}
        </Txt>
        <TrustLine trust={claim.counterparty.trust} />
      </parts.Row>
      {live && course ? (
        <View style={styles.time}>
          <Txt variant="title" role="heading">
            {claim.state === 'awaiting_giver'
              ? giver
                ? t('claim.awaiting.giver', { name: other })
                : t('claim.awaiting')
              : parcel
                ? parcel.sent_at
                  ? t('claim.ships.goneTitle', { company: companyOf(parcel, i18n) })
                  : t('claim.ships.waitTitle')
                : giver
                  ? t('claim.reserved.giverBody', { until })
                  : t('claim.reserved', { until })}
          </Txt>
          {/* The time to bring it to the company is up to the giver alone. */}
          {parcel && (parcel.sent_at || !giver) ? null : (
            <parts.TimeLeft wide {...course} text={timeLeft(deadline, now, i18n)} />
          )}
        </View>
      ) : null}
    </>
  );
}

function timeLeft(deadline: string | null, now: Date, { count }: ReturnType<typeof useI18n>): string {
  const minutes = Math.max(1, Math.round((Date.parse(deadline ?? '') - now.getTime()) / 60_000));
  return minutes > 90
    ? count('time.hoursLeft', Math.round(minutes / 60))
    : count('time.minutesLeft', minutes);
}

function Waiting({ claim }: { claim: Claim }) {
  const i18n = useI18n();
  const until = claim.accept_by ? i18n.until(new Date(claim.accept_by), serverNow()) : '';
  const missed = claim.counterparty.no_shows_90d;
  // Of a newcomer there is nothing to say yet.
  const known = missed !== null && (missed > 0 || claim.counterparty.trust.deals > 0);
  return (
    <>
      {known ? (
        <Txt variant="bodyBold">
          {missed > 0 ? i18n.count('trust.noShows', missed) : i18n.t('trust.noShowsNone')}
        </Txt>
      ) : null}
      <Txt>
        {i18n.t(claim.role === 'giver' ? 'claim.awaiting.giverBody' : 'claim.awaiting.receiver', { until })}
      </Txt>
    </>
  );
}

function AcceptOrDecline({ claim }: { claim: Claim }) {
  const { t } = useI18n();
  const accept = useClaimAction(() => api.accept(claim.id));
  const decline = useClaimAction(() => api.decline(claim.id));
  const busy = accept.isPending || decline.isPending;
  return (
    <>
      <ErrorNote error={accept.error ?? decline.error} />
      <Button icon="check" label={t('claim.accept')} busy={busy} onPress={() => accept.mutate()} />
      <Button kind="quiet" label={t('claim.decline')} disabled={busy} onPress={() => decline.mutate()} />
    </>
  );
}

const PLACES = {
  door: 'claim.atDoor',
  landmark: 'claim.atLandmark',
  third: 'claim.atThird',
} as const;

function Reserved({ claim }: { claim: Claim }) {
  const i18n = useI18n();
  const { t } = i18n;
  const { pickup } = claim;
  const receiver = claim.role === 'receiver';
  return (
    <>
      <Facts
        facts={[
          pickup !== null && {
            label: t('claim.address'),
            value: i18n.list([
              addressText(pickup.address, pickup.address_note, i18n),
              pickup.place === 'premises' ? null : t(PLACES[pickup.place]),
            ]),
          },
          Boolean(pickup?.keeper) && {
            label: t('claim.keeper'),
            value: i18n.list([pickup?.keeper?.name, pickup?.keeper?.phone]),
          },
          Boolean(pickup?.phone) && { label: t('claim.phone'), value: pickup?.phone },
          claim.total_price !== null && {
            label: t('claim.total'),
            value: i18n.list([i18n.price(Number(claim.total_price)), t('claim.totalHint')]),
          },
          { label: t('receipt.record'), value: claim.record_no },
        ]}
      />
      {receiver && pickup ? (
        <Button
          kind="secondary"
          icon="directions"
          label={t('listing.directions')}
          onPress={() =>
            openDirections(
              pickup,
              addressText(pickup.address, pickup.address_note, i18n) || claim.listing.title,
            )
          }
        />
      ) : null}
    </>
  );
}

const companyOf = ({ carrier }: NonNullable<Claim['shipping']>, { language }: ReturnType<typeof useI18n>) =>
  language === 'ar' ? carrier.name_ar : carrier.name_en;

/** A company brings it (section 31). */
function Shipped({ claim }: { claim: Claim }) {
  const i18n = useI18n();
  const { t } = i18n;
  const { shipping } = claim;
  if (!shipping) return null;
  const { carrier, sent_at, ref } = shipping;
  const receiver = claim.role === 'receiver';
  const now = sent_at
    ? receiver
      ? 'claim.ships.onWay'
      : 'claim.ships.onWayGiver'
    : receiver
      ? 'claim.ships.waiting'
      : 'claim.ships.giver';
  return (
    <>
      <Txt>{t(now)}</Txt>
      <Facts
        facts={[
          {
            label: t('claim.ships'),
            value: i18n.list([companyOf(shipping, i18n), carrier.phone]),
          },
          Boolean(ref) && { label: t('claim.ships.ref'), value: ref ?? '' },
          claim.total_price !== null && {
            label: t('claim.total'),
            value: i18n.price(Number(claim.total_price)),
          },
          { label: t('receipt.record'), value: claim.record_no },
        ]}
      />
    </>
  );
}

function Arrived({ claim }: { claim: Claim }) {
  const { t } = useI18n();
  const arrived = useClaimAction(() =>
    api.handover(claim.id, { client_event_id: newId(), method: 'attest', occurred_at: toTs(serverNow()) }),
  );
  return (
    <>
      <ErrorNote error={arrived.error} />
      <Button
        icon="check"
        label={t('claim.ships.got')}
        note={t('claim.ships.gotNote')}
        busy={arrived.isPending}
        onPress={() => arrived.mutate()}
      />
    </>
  );
}

function Contact({ claim }: { claim: Claim }) {
  const { t } = useI18n();
  const chat = useMutation({
    mutationFn: () => api.openConversation({ claim_id: claim.id }),
    onSuccess: (conversation) => {
      openedConversation(conversation);
      router.push({ pathname: '/chat/[id]', params: { id: conversation.id } });
    },
  });
  const share = useClaimAction((on: boolean) => api.sharePhone(claim.id, on));
  const { phone } = claim.counterparty;
  const myPhone = useUser()?.phone;
  return (
    <>
      <ErrorNote error={chat.error ?? share.error} />
      <View style={styles.pair}>
        <View style={styles.half}>
          <Button
            kind="secondary"
            icon="chat"
            label={t('listing.message')}
            busy={chat.isPending}
            onPress={() => chat.mutate()}
          />
        </View>
        {phone ? (
          <View style={styles.half}>
            <Button
              kind="secondary"
              icon="phone"
              label={t('listing.call')}
              onPress={() => callPhone(phone)}
            />
          </View>
        ) : null}
      </View>
      {claim.state === 'reserved' && !myPhone ? (
        <Button
          kind="quiet"
          icon="phone"
          label={t('claim.addPhone')}
          onPress={() => router.push('/account')}
        />
      ) : claim.state === 'reserved' ? (
        <Toggle
          label={t('claim.sharePhone')}
          value={claim.my_phone_shared}
          disabled={share.isPending}
          onChange={(on) => share.mutate(on)}
        />
      ) : null}
    </>
  );
}

function PickupCode({ claim }: { claim: Claim }) {
  const { t, digits } = useI18n();
  const { colors } = useTheme();
  const code = (claim.proof_kit ?? savedKit(claim.id))?.pickup_code;
  if (!code) return null;
  return (
    <View style={[styles.code, { backgroundColor: colors.raised, borderColor: colors.line }]}>
      <Txt variant="bodyBold">{t('claim.pickupCode')}</Txt>
      <Txt
        variant="priceHero"
        align="center"
        aria-label={digits(code.split('').join(' '))}
        style={styles.codeDigits}
      >
        {digits(`${code.slice(0, 3)} ${code.slice(3)}`)}
      </Txt>
      <Txt variant="meta" color={colors.inkSoft}>
        {t('claim.pickupCodeHint')}
      </Txt>
    </View>
  );
}

/** The answer to "handed over" or "received"; the question itself is the heading of the receipt. */
function Confirm({ claim }: { claim: Claim }) {
  const { t } = useI18n();
  const confirm = useClaimAction((agree: boolean) => api.confirm(claim.id, agree));
  return (
    <>
      <ErrorNote error={confirm.error} />
      <Button
        icon="check"
        label={t('confirm.yes')}
        busy={confirm.isPending}
        onPress={() => confirm.mutate(true)}
      />
      <Button
        kind="danger"
        label={t('confirm.no')}
        disabled={confirm.isPending}
        onPress={() => confirm.mutate(false)}
      />
    </>
  );
}

/** The quieter exits of an open reservation. */
function OtherWays({ claim }: { claim: Claim }) {
  const { t } = useI18n();
  const now = useNow();
  const [asking, setAsking] = useState<'received' | 'absent' | null>(null);
  const close = () => setAsking(null);
  const received = useClaimAction(
    () =>
      api.handover(claim.id, { client_event_id: newId(), method: 'attest', occurred_at: toTs(serverNow()) }),
    { onSuccess: close },
  );
  const absent = useClaimAction(
    async () => {
      // The distance to the pickup point helps the admins; it is never a condition.
      const here = await readPosition().catch(() => null);
      return api.giverAbsent(claim.id, here ? { ...here.at, accuracy_m: here.accuracy } : undefined);
    },
    { onSuccess: close },
  );
  if (claim.role === 'giver') return <Cancel claim={claim} />;
  const started = now >= new Date(claim.listing.pickup_start);
  return (
    <>
      <Button kind="quiet" label={t('claim.received')} onPress={() => setAsking('received')} />
      {started ? (
        <Button kind="quiet" label={t('claim.giverAbsent')} onPress={() => setAsking('absent')} />
      ) : null}
      <Cancel claim={claim} />
      <Ask
        open={asking === 'received'}
        title={t('claim.received')}
        body={t('claim.received.ask')}
        yes={t('claim.received')}
        busy={received.isPending}
        onYes={() => received.mutate()}
        onClose={close}
      >
        <ErrorNote error={received.error} />
      </Ask>
      <Ask
        danger
        open={asking === 'absent'}
        title={t('claim.giverAbsent')}
        body={t('claim.giverAbsent.ask')}
        yes={t('claim.giverAbsent')}
        busy={absent.isPending}
        onYes={() => absent.mutate()}
        onClose={close}
      >
        <ErrorNote error={absent.error} />
      </Ask>
    </>
  );
}

function Cancel({ claim }: { claim: Claim }) {
  const { t } = useI18n();
  const [open, setOpen] = useState(false);
  const [reason, setReason] = useState('');
  const giver = claim.role === 'giver';
  const cancel = useClaimAction(() => api.cancel(claim.id, reason.trim() || undefined), {
    onSuccess: () => setOpen(false),
  });
  return (
    <>
      <Button kind="quiet" label={t('claim.cancel')} onPress={() => setOpen(true)} />
      <Ask
        danger
        open={open}
        title={t('claim.cancel')}
        body={t('claim.cancel.ask')}
        yes={t('claim.cancel')}
        busy={cancel.isPending}
        disabled={giver && reason.trim().length < 2}
        onYes={() => cancel.mutate()}
        onClose={() => setOpen(false)}
      >
        {giver ? (
          <Field label={t('claim.cancel.reason')} value={reason} onChangeText={setReason} maxLength={200} />
        ) : null}
        <ErrorNote error={cancel.error} />
      </Ask>
    </>
  );
}

function Block({ claim }: { claim: Claim }) {
  const { t } = useI18n();
  const [open, setOpen] = useState(false);
  const block = useMutation({ mutationFn: () => api.block({ claim_id: claim.id }) });
  if (block.isSuccess) return <Banner kind="ok" text={t('claim.blocked')} />;
  return (
    <>
      <Button kind="quiet" label={t('claim.block')} onPress={() => setOpen(true)} />
      <Ask
        danger
        open={open}
        title={t('claim.block')}
        body={t('claim.block.ask')}
        yes={t('claim.block')}
        busy={block.isPending}
        onYes={() => block.mutate()}
        onClose={() => setOpen(false)}
      >
        <ErrorNote error={block.error} />
      </Ask>
    </>
  );
}

const styles = StyleSheet.create({
  body: { padding: space.gutter, gap: space.md },
  subjectPhoto: { width: 108 },
  time: { paddingHorizontal: space.gutter, paddingTop: space.md, gap: space.xs },
  pair: { flexDirection: 'row', gap: space.sm },
  half: { flex: 1, minWidth: 0 },
  code: { borderWidth: border.hairline, borderRadius: radius.control, padding: space.md },
  // Read in threes, left to right in both languages.
  codeDigits: { writingDirection: 'ltr' },
});
