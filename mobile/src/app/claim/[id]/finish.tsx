import { onlineManager } from '@tanstack/react-query';
import { router, useLocalSearchParams } from 'expo-router';
import { useEffect, useRef, useState } from 'react';
import { StyleSheet, View } from 'react-native';
import { ApiError } from '@/api/client';
import { useClaim, useConfig } from '@/api/queries';
import type { Claim } from '@/api/types';
import { Banner } from '@/components/Banner';
import { Button } from '@/components/Button';
import { CodeEntry } from '@/components/CodeEntry';
import { ErrorNote } from '@/components/ErrorNote';
import { errorHaptic } from '@/components/haptics';
import { Loading } from '@/components/Loading';
import { Meeting } from '@/components/Meeting';
import { arrangeTiles } from '@/components/pictos';
import { NumberTiles } from '@/components/NumberTiles';
import { QrReader } from '@/components/QrReader';
import { Screen } from '@/components/Screen';
import { Ask } from '@/components/Sheet';
import { TabBar, type Tab } from '@/components/TabBar';
import { Txt } from '@/components/Txt';
import { useI18n } from '@/i18n';
import { otherSide } from '@/lib/describe';
import { fromBase64Url, parseQr, stepOf } from '@/lib/proof';
import { serverUnix } from '@/lib/clock';
import { useHandover } from '@/lib/useHandover';
import { useTiles } from '@/lib/useTiles';
import { useUser } from '@/state/session';
import { GovernorateScope } from '@/theme/ThemeProvider';
import { space } from '@/theme/tokens';

export default function FinishScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const { t } = useI18n();
  const query = useClaim(id);
  if (!query.data) {
    return (
      <Screen flush title={t('claim.finish')}>
        <Loading error={query.error} onRetry={() => void query.refetch()} />
      </Screen>
    );
  }
  return (
    <GovernorateScope code={query.data.listing.governorate}>
      <Finishing claim={query.data} />
    </GovernorateScope>
  );
}

type Way = 'tap' | 'scan' | 'type' | 'off';
const WAYS: readonly Tab[] = [
  { name: 'tap', label: 'finish.tab.tap', full: 'finish.tap', icon: 'tiles' },
  { name: 'scan', label: 'finish.tab.scan', full: 'finish.scan', icon: 'scan' },
  { name: 'type', label: 'finish.tab.type', full: 'finish.type', icon: 'keys' },
  { name: 'off', label: 'finish.tab.off', full: 'finish.phoneOff', icon: 'offline' },
];

function Finishing({ claim }: { claim: Claim }) {
  const i18n = useI18n();
  const { t } = i18n;
  // Pressing is the easiest way but needs the network, so without one the screen opens on typing. It stays on
  // what was opened: a network that comes back must not take the keypad away.
  const [chosen, setWay] = useState<Way | null>(() => (onlineManager.isOnline() ? null : 'type'));
  /** Explains the change of page once; a page someone chose needs no explanation. */
  const [cutOff, setCutOff] = useState(() => !onlineManager.isOnline());
  const handover = useHandover(claim);
  const receiver = otherSide(claim, i18n);
  const me = useUser()?.first_name ?? '';

  // Finished from the other side, or cancelled while this screen was open.
  const gone = claim.state !== 'reserved' && !handover.isPending;
  useEffect(() => {
    if (gone) router.dismissTo({ pathname: '/claim/[id]', params: { id: claim.id } });
  }, [gone, claim.id]);
  const failed = handover.error;
  useEffect(() => {
    if (failed) errorHaptic();
  }, [failed]);

  const tapUsed = !claim.proof.tap_allowed || handover.tapSpent;
  const wanted = chosen ?? 'tap';
  const way = wanted === 'tap' && tapUsed ? 'type' : wanted;
  const open = (next: Way) => {
    handover.reset();
    setCutOff(false);
    setWay(next);
  };

  if (handover.saved) {
    return (
      <Screen flush title={t('finish.title', { name: receiver })}>
        {/* The halves join only when this phone could check the proof itself; the rest waits for the server. */}
        <Meeting giver={claim.provider.name ?? me} receiver={receiver} together={handover.saved.verified} />
        <View style={styles.words}>
          <Txt variant="title" role="heading">
            {t('finish.saved')}
          </Txt>
          <Txt>{t('finish.savedBody')}</Txt>
          <Button label={t('tab.dates')} onPress={() => router.dismissTo('/dates')} />
        </View>
      </Screen>
    );
  }

  return (
    <View style={styles.screen}>
      <Screen flush root={false} title={t('finish.title', { name: receiver })}>
        {way === 'tap' ? (
          <Tap
            claim={claim}
            handover={handover}
            receiver={receiver}
            onOffline={() => {
              setCutOff(true);
              setWay((now) => now ?? 'type');
            }}
            onOther={open}
          />
        ) : null}
        {way === 'scan' ? <Scan claim={claim} handover={handover} /> : null}
        {way === 'type' ? (
          <Type
            key="type"
            handover={handover}
            hint={t('finish.typeHint')}
            notice={tapUsed ? t('finish.tapUsed') : cutOff ? t('finish.tapOffline') : undefined}
          />
        ) : null}
        {way === 'off' ? (
          <>
            <Type key="off" codeOnly handover={handover} hint={t('finish.codeHint', { name: receiver })} />
            <NoCode handover={handover} receiver={receiver} />
          </>
        ) : null}
      </Screen>
      <TabBar
        tabs={tapUsed ? WAYS.filter((item) => item.name !== 'tap') : WAYS}
        current={way}
        onPress={(name) => open(name as Way)}
      />
    </View>
  );
}

type Handover = ReturnType<typeof useHandover>;

/** What the last try answered, in the words of this screen. */
function Outcome({ error }: { error: unknown }) {
  const { t, count } = useI18n();
  if (!(error instanceof ApiError) || error.code !== 'WRONG_CODE') return <ErrorNote error={error} />;
  const left = Number(error.details.attempts_left);
  if (error.details.method === 'live_tap') return <Banner kind="error" text={t('finish.wrongTap')} />;
  return <Banner kind="error" text={left > 0 ? count('finish.wrong', left) : t('finish.wrongLast')} />;
}

interface TapProps {
  claim: Claim;
  handover: Handover;
  receiver: string;
  onOffline: () => void;
  onOther: (way: Way) => void;
}

function Tap({ claim, handover, receiver, onOffline, onOther }: TapProps) {
  const { t } = useI18n();
  const expired = handover.error instanceof ApiError && handover.error.code === 'TILES_EXPIRED';
  const { state, tiles } = useTiles(claim.id, expired ? handover.submittedAt : 0, onOffline);
  const usable = tiles && arrangeTiles(tiles);

  if (state === 'ready' && usable) {
    return (
      <>
        <Txt variant="heading" style={styles.prompt}>
          {t('finish.pickTile')}
        </Txt>
        <Outcome error={handover.error} />
        <NumberTiles
          codes={usable}
          disabled={handover.isPending}
          onPick={(number) => handover.send({ method: 'live_tap', number })}
        />
      </>
    );
  }
  if (state === 'offline') {
    return (
      <>
        <Banner kind="urgent" icon="offline" text={t('finish.tapOffline')} />
        <View style={styles.words}>
          <Button icon="keys" label={t('finish.type')} onPress={() => onOther('type')} />
          <Button icon="scan" label={t('finish.scan')} onPress={() => onOther('scan')} />
        </View>
      </>
    );
  }
  if (state === 'syncing') return <Loading text={t('finish.syncing')} />;
  return (
    <View style={styles.words}>
      <Loading text={t('finish.waiting')} />
      <Txt align="center">{t('finish.waitingBody', { name: receiver })}</Txt>
    </View>
  );
}

function Scan({ claim, handover }: { claim: Claim; handover: Handover }) {
  const { t } = useI18n();
  const keys = useConfig()?.qr_public_keys;
  const [problem, setProblem] = useState<string | null>(null);
  const seen = useRef('');
  const read = (text: string) => {
    // A camera reports the same square many times a second.
    if (text === seen.current && handover.isPending) return;
    seen.current = text;
    const known = Object.fromEntries((keys ?? []).map(({ kid, key }) => [kid, fromBase64Url(key)]));
    const qr = parseQr(text, known);
    // Without the server's public key the phone cannot judge; the server will.
    if (!qr && keys) return setProblem(t('finish.badQr'));
    if (qr && qr.claimId !== claim.id) return setProblem(t('finish.otherClaim'));
    setProblem(null);
    const fresh = qr !== null && Math.abs(qr.step - stepOf(serverUnix())) <= 2;
    handover.send({ method: 'qr', qr: text }, fresh);
  };
  return (
    <>
      {problem ? <Banner kind="error" text={problem} /> : <Outcome error={handover.error} />}
      <QrReader onText={read} paused={handover.isPending} />
    </>
  );
}

interface TypeProps {
  handover: Handover;
  hint: string;
  notice?: string;
  codeOnly?: boolean;
}

/** One keypad for both numbers: 4 digits from the screen, 6 from the paper. */
function Type({ handover, hint, notice, codeOnly }: TypeProps) {
  const { t } = useI18n();
  const [value, setValue] = useState('');
  const send = (typed: string) => {
    setValue('');
    if (typed.length === 6) handover.send({ method: 'pickup_code', code: typed });
    else handover.send({ method: 'live_type', number: typed });
  };
  const failed = handover.error;
  return (
    <>
      {failed ? <Outcome error={failed} /> : notice ? <Banner kind="urgent" text={notice} /> : null}
      <Txt style={styles.prompt}>{hint}</Txt>
      <CodeEntry
        value={value}
        length={6}
        wrong={Boolean(failed) && value === ''}
        disabled={handover.isPending}
        onChange={(next) => {
          if (failed) handover.reset();
          setValue(next);
        }}
        onComplete={send}
      />
      {codeOnly ? null : (
        <View style={styles.words}>
          <Button
            icon="check"
            label={t('finish.confirm')}
            disabled={value.length !== 4}
            busy={handover.isPending}
            onPress={() => send(value)}
          />
        </View>
      )}
    </>
  );
}

function NoCode({ handover, receiver }: { handover: Handover; receiver: string }) {
  const { t } = useI18n();
  const [open, setOpen] = useState(false);
  return (
    <View style={styles.words}>
      <Button kind="quiet" label={t('finish.noCode')} onPress={() => setOpen(true)} />
      <Ask
        open={open}
        title={t('finish.noCode')}
        body={t('finish.noCode.ask', { name: receiver })}
        yes={t('finish.noCode')}
        busy={handover.isPending}
        onYes={() => {
          setOpen(false);
          handover.send({ method: 'attest' });
        }}
        onClose={() => setOpen(false)}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1 },
  prompt: { paddingHorizontal: space.gutter, paddingVertical: space.sm },
  words: { padding: space.gutter, gap: space.md },
});
