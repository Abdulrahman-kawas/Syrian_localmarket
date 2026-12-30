import { useQuery } from '@tanstack/react-query';
import { useState } from 'react';
import { Link, useParams } from 'react-router';
import { api } from '../api/endpoints';
import type { Trace } from '../api/types';
import { useI18n } from '../i18n';
import { saveFile } from '../lib/saveFile';
import { householdOf, traceCsv, traceOf, type TracedClaim } from '../lib/trace';
import { EventTable } from '../ui/EventTable';
import { ListingActs } from '../ui/ListingActs';
import { Code, Facts, Governorate, PersonName, State, Table } from '../ui/parts';
import { ReportCard } from '../ui/ReportCard';

/** The page the whole record exists for: who gave, who received, how it was proved, and who else took. */
export function TracePage() {
  const { t } = useI18n();
  const { by, id = '' } = useParams();
  const query = useQuery({
    queryKey: ['trace', by, id],
    queryFn: () => (by === 'claim' ? api.traceClaim(id) : api.traceListing(id)),
  });
  return (
    <>
      <h1>{t('trace.title')}</h1>
      <State query={query} />
      {query.data ? <Record key={id} trace={query.data} claimId={by === 'claim' ? id : null} /> : null}
    </>
  );
}

function Record({ trace, claimId }: { trace: Trace; claimId: string | null }) {
  const { t, word, time, number, language } = useI18n();
  const claim = claimId ? traceOf(trace, claimId) : null;
  const [wide, setWide] = useState(claim === null);
  const { listing, pickup } = trace;
  const name = claim?.taker.record_no ?? listing.id;
  return (
    <>
      <div className="head">
        <h2>
          {claim ? (
            <>
              <Code>{claim.taker.record_no}</Code>
              {' · '}
            </>
          ) : null}
          <bdi>{listing.title}</bdi>
        </h2>
        {claim ? <span className="tag strong">{word('claimState', claim.taker.state)}</span> : null}
        <Governorate code={listing.governorate} />
        <div className="row end">
          <button
            type="button"
            onClick={() => saveFile(`${name}.json`, 'application/json', JSON.stringify(trace, null, 2))}
          >
            {t('trace.exportJson')}
          </button>
          <button type="button" onClick={() => saveFile(`${name}.csv`, 'text/csv', traceCsv(trace.events))}>
            {t('trace.exportCsv')}
          </button>
        </div>
      </div>
      <p
        className={`note ${trace.chain_valid ? 'ok' : 'danger'}`}
        role={trace.chain_valid ? undefined : 'alert'}
      >
        {t(trace.chain_valid ? 'trace.chain.ok' : 'trace.chain.broken')}
      </p>

      {claim ? <Handover claim={claim} trace={trace} /> : <p className="soft">{t('trace.choose')}</p>}

      <section>
        <h2>{t('trace.takers', { n: trace.takers.length })}</h2>
        <Table
          label={t('trace.takers', { n: trace.takers.length })}
          empty={t('trace.noTakers')}
          rows={trace.takers}
          rowKey={(taker) => taker.claim_id}
          here={(taker) => taker.claim_id === claimId}
          columns={[
            {
              head: t('trace.record'),
              cell: (taker) => (
                <Link to={`/trace/claim/${taker.claim_id}`}>
                  <Code>{taker.record_no}</Code>
                </Link>
              ),
            },
            { head: t('col.person'), cell: (taker) => <PersonName person={taker.person} /> },
            { head: t('col.phone'), cell: (taker) => <Code>{taker.person.phone}</Code> },
            { head: t('trace.quantity'), className: 'number', cell: (taker) => number(taker.quantity) },
            { head: t('col.status'), cell: (taker) => word('claimState', taker.state) },
            { head: t('trace.when'), cell: (taker) => time(taker.completed_at) },
            {
              head: t('trace.method'),
              cell: (taker) => (taker.method ? word('method', taker.method) : t('common.none')),
            },
          ]}
        />
      </section>

      <section>
        <div className="head">
          <h2>{t('trace.events')}</h2>
          {claim ? (
            <button type="button" className="link" onClick={() => setWide(!wide)}>
              {t(wide ? 'trace.eventsClaim' : 'trace.eventsAll')}
            </button>
          ) : null}
        </div>
        <EventTable label={t('trace.events')} events={claim && !wide ? claim.events : trace.events} links />
      </section>

      <section>
        <h2>{t('trace.listing')}</h2>
        <Facts
          facts={[
            [t('col.status'), word('listingStatus', trace.status)],
            [t('col.kind'), word('offer', listing.offer_type)],
            [
              t('col.giver'),
              listing.provider.name ? (
                <Link key="p" to={`/providers/${listing.provider.id}`}>
                  {listing.provider.name}
                </Link>
              ) : (
                <PersonName key="p" person={householdOf(trace)} />
              ),
            ],
            [t('col.until'), time(listing.pickup_end)],
            [
              t('trace.pickup'),
              <>
                <bdi>
                  {pickup.address_note ?? (language === 'ar' ? listing.area.name_ar : listing.area.name_en)}
                </bdi>{' '}
                <span className="soft">
                  <Code>{`${pickup.lat}, ${pickup.lng}`}</Code>
                </span>
              </>,
            ],
          ]}
        />
        <ListingActs id={listing.id} status={trace.status} takers />
      </section>

      {trace.reports.length ? (
        <section>
          <h2>{t('trace.reports')}</h2>
          {trace.reports.map((report) => (
            <ReportCard key={report.id} report={report} here />
          ))}
        </section>
      ) : null}
      <p className="soft">{t('trace.private')}</p>
    </>
  );
}

function Handover({ claim, trace }: { claim: TracedClaim; trace: Trace }) {
  const { t, word, time, number } = useI18n();
  const { taker, done, failed, answer } = claim;
  const { provider } = trace.listing;
  const kind = word('kind', provider.kind);
  const giver = done?.giver ?? householdOf(trace);
  return (
    <>
      <div className={done ? 'handover' : 'handover open'}>
        <div className="giver">
          <p>{t('trace.from')}</p>
          <strong>
            {provider.name ? (
              <Link to={`/providers/${provider.id}`}>{provider.name}</Link>
            ) : (
              <PersonName person={giver} />
            )}
          </strong>
          <p>{kind}</p>
          {provider.name && giver ? (
            <p>
              {`${t('trace.handedBy')}: `}
              <PersonName person={giver} />
            </p>
          ) : null}
          <p>
            <Code>{giver?.phone}</Code>
          </p>
        </div>
        <div className="receiver">
          <p>{t('trace.to')}</p>
          <strong>
            <PersonName person={taker.person} />
          </strong>
          <p>
            <Code>{taker.person.phone}</Code>
          </p>
          {done?.by_delegate ? <p className="urgent">{t('trace.delegate')}</p> : null}
          {done ? null : <p className="urgent">{t('trace.notYet')}</p>}
        </div>
      </div>
      <Facts
        facts={[
          done !== null && [t('trace.when'), time(done.occurred_at)],
          taker.method !== null && [t('trace.method'), word('method', taker.method)],
          taker.strength !== null && [
            t('trace.strength'),
            <span key="s" className={taker.strength < 2 ? 'urgent' : undefined}>
              {t('trace.strengthOf', { n: taker.strength })}
            </span>,
          ],
          answer !== null && [
            t('col.status'),
            <span key="a" className={answer === 'confirmed' ? 'ok' : 'danger'}>
              {t(`trace.${answer}`)}
            </span>,
          ],
          [
            t('trace.failed'),
            failed.count ? (
              <span className="urgent">
                {t('trace.failedOf', {
                  n: failed.count,
                  methods: failed.methods.map((method) => word('method', method)).join('، '),
                })}
              </span>
            ) : (
              t('common.none')
            ),
          ],
          [t('trace.quantity'), number(taker.quantity)],
          done?.distance_m != null && [t('trace.distance'), t('trace.metres', { n: done.distance_m })],
        ]}
      />
    </>
  );
}
