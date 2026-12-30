import { useMutation, useQueryClient } from '@tanstack/react-query';
import { useState, type ReactNode } from 'react';
import { Link } from 'react-router';
import { api } from '../api/endpoints';
import { CHECK_STATES, type Address, type Check, type Move, type Point } from '../api/types';
import { useI18n, type I18n } from '../i18n';
import { Act } from '../ui/Act';
import { useFilter } from '../ui/Filters';
import { Code, Facts, Governorate, More, PersonName, personOf, Photos, State } from '../ui/parts';
import { Tabs } from '../ui/Tabs';
import { usePages } from '../ui/usePages';

const PLACES = 5;
/** Opened outside: this place holds no map, and a street map says more than two numbers. */
function Spot({ at }: { at: Point }) {
  const [lat, lng] = [at.lat.toFixed(PLACES), at.lng.toFixed(PLACES)];
  return (
    <a
      href={`https://www.openstreetmap.org/?mlat=${lat}&mlon=${lng}#map=18/${lat}/${lng}`}
      target="_blank"
      rel="noreferrer"
    >
      <Code>{`${lat}, ${lng}`}</Code>
    </a>
  );
}

const addressLine = ({ street, building, floor, landmark, quarter }: Address, language: string) =>
  [street, building, floor, landmark, quarter].filter(Boolean).join(language === 'ar' ? '، ' : ', ');

type Fact = readonly [label: string, value: ReactNode];
const moveFacts = ({ from, to, distance_m, address }: Move, { t, language }: I18n): Fact[] => [
  [t('checks.move.from'), <Spot key="from" at={from} />],
  [t('checks.move.to'), <Spot key="to" at={to} />],
  [t('checks.move.distance'), t('checks.metres', { n: distance_m })],
  ...(address
    ? [[t('checks.move.address'), <bdi key="a">{addressLine(address, language)}</bdi>] as const]
    : []),
];

/** Who asked to be verified: whoever waits longest is on top. */
export function ChecksPage() {
  const { t, word } = useI18n();
  const [asked] = useFilter('state');
  const state = asked || 'pending';
  const query = usePages('checks', api.checks, { state });
  // The card is gone once it is decided, so what happened is said here.
  const [said, setSaid] = useState('');
  return (
    <>
      <h1>{t('nav.checks')}</h1>
      <Tabs
        name="state"
        label={t('col.status')}
        options={CHECK_STATES.map((value) => [value, word('check', value)] as const)}
      />
      <p role="status" className={said ? 'note ok' : undefined}>
        {said}
      </p>
      <State query={query} />
      {query.isSuccess && query.rows.length === 0 ? <p className="soft">{t('checks.none')}</p> : null}
      {query.rows.map((check) => (
        <CheckCard key={check.id} check={check} onDecided={setSaid} />
      ))}
      <More query={query} />
    </>
  );
}

function CheckCard({ check, onDecided }: { check: Check; onDecided: (text: string) => void }) {
  const i18n = useI18n();
  const { t, word, time, error, language } = i18n;
  const queries = useQueryClient();
  const { provider, user, move } = check;
  const name = provider?.name ?? personOf(user).name;
  const approve = useMutation({
    mutationFn: () => api.decide(check.id, true),
    onSuccess: async () => {
      onDecided(t(move ? 'checks.move.approved' : 'checks.approved', { name }));
      await queries.invalidateQueries();
    },
  });
  return (
    <section className="report" aria-label={name}>
      <div className="head">
        <h2>
          {provider ? (
            <Link to={`/providers/${provider.id}`}>
              <bdi>{name}</bdi>
            </Link>
          ) : (
            <PersonName person={personOf(user)} />
          )}
        </h2>
        <span className="tag">{provider ? word('kind', provider.kind) : t('hit.user')}</span>
        <Governorate code={provider?.governorate ?? user.governorate} />
        <span className="soft end">{time(check.submitted_at)}</span>
      </div>
      {move ? <p className="note">{t('checks.moved')}</p> : null}
      <Photos large images={check.images} alt={t('checks.photo', { name })} />
      <Facts
        facts={[
          provider !== null && [t('checks.asker'), <PersonName key="u" person={personOf(user)} />],
          [t('col.phone'), <Code key="p">{provider?.phone ?? user.phone ?? t('common.none')}</Code>],
          provider !== null && [
            t('checks.area'),
            language === 'ar' ? provider.area.name_ar : provider.area.name_en,
          ],
          ...(move ? moveFacts(move, i18n) : []),
          check.register_no !== null && [t('checks.register'), <Code key="r">{check.register_no}</Code>],
          check.note !== null && [t('col.note'), <bdi key="n">{check.note}</bdi>],
          provider !== null &&
            provider.verify_by !== null && [t('checks.verifyBy'), time(provider.verify_by)],
          check.decided_at !== null && [t('checks.decided'), time(check.decided_at)],
          check.reason !== null && [t('checks.reason'), <bdi key="w">{check.reason}</bdi>],
        ]}
      />
      {check.state === 'pending' ? (
        <div className="row">
          <button
            type="button"
            className="main"
            disabled={approve.isPending}
            onClick={() => approve.mutate()}
          >
            {t(approve.isPending ? 'common.loading' : move ? 'checks.move.approve' : 'checks.approve')}
          </button>
          <Act
            danger
            label="checks.refuse"
            body="checks.refuse.body"
            fields="reason"
            run={async ({ reason }) => {
              await api.decide(check.id, false, reason);
              onDecided(t('checks.refused', { name }));
            }}
          />
        </div>
      ) : null}
      {approve.error ? (
        <p role="alert" className="note danger">
          {error(approve.error)}
        </p>
      ) : null}
    </section>
  );
}
