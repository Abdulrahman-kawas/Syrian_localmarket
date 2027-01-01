import { useQuery } from '@tanstack/react-query';
import { Fragment } from 'react';
import { Link } from 'react-router';
import { api } from '../api/endpoints';
import type { Overview } from '../api/types';
import { useI18n, type StringKey } from '../i18n';
import { Governorate, State, Table } from '../ui/parts';

const WORKER_SILENT_MS = 5 * 60_000;
const METHODS = ['qr', 'live_tap', 'live_type', 'pickup_code', 'attest'] as const;

/** What needs a person comes first; the counts are below it, and there is nothing that moves by itself. */
export function OverviewPage() {
  const { t, time } = useI18n();
  const query = useQuery({ queryKey: ['overview'], queryFn: api.overview, refetchInterval: 60_000 });
  return (
    <>
      <div className="head">
        <h1>{t('nav.overview')}</h1>
        {query.data ? (
          <span className="soft end">
            {t('common.now', { time: time(new Date(query.dataUpdatedAt).toISOString()) })}
          </span>
        ) : null}
      </div>
      <State query={query} />
      {query.data ? <Numbers overview={query.data} seenAt={query.dataUpdatedAt} /> : null}
    </>
  );
}

function Numbers({ overview, seenAt }: { overview: Overview; seenAt: number }) {
  const { t, word, number, time } = useI18n();
  const attention: (readonly [StringKey, number, string])[] = [
    ['overview.reports', overview.reports_open, '/reports?status=open'],
    ['overview.disputes', overview.disputes_open, '/reports?status=open&kind=disputed_handover'],
    ['overview.frozen', overview.listings_frozen, '/offers?status=frozen'],
    ['overview.jobs', overview.jobs_dead, '/jobs'],
    ['overview.checks', overview.verifications_pending, '/checks'],
  ];
  const waiting = attention.filter(([, count]) => count > 0);
  const { worker_last_seen: worker } = overview;
  const silent = worker === null || seenAt - Date.parse(worker) > WORKER_SILENT_MS;
  const most = Math.max(1, ...METHODS.map((method) => overview.by_method[method]));
  const numbers: (readonly [StringKey, number])[] = [
    ['overview.active', overview.listings_active],
    ['overview.open', overview.claims_open],
    ['overview.awaiting', overview.awaiting_now],
    ['overview.today', overview.completed_today],
    ['overview.week', overview.completed_7d],
    ['overview.unconfirmed', overview.attest_unconfirmed],
  ];
  return (
    <>
      <section>
        <h2>{t('overview.attention')}</h2>
        {silent ? (
          <p className="note danger">
            {worker ? t('overview.worker.dead', { time: time(worker) }) : t('overview.worker.never')}
          </p>
        ) : null}
        {waiting.length === 0 && !silent ? <p className="note ok">{t('overview.quiet')}</p> : null}
        <div className="row">
          {waiting.map(([label, count, to]) => (
            <Link key={label} className="button" to={to}>
              {`${t(label)}: ${number(count)}`}
            </Link>
          ))}
        </div>
      </section>
      <section>
        <h2>{t('overview.numbers')}</h2>
        <dl className="numbers">
          {numbers.map(([label, count]) => (
            <div key={label}>
              <dt>{t(label)}</dt>
              <dd>{number(count)}</dd>
            </div>
          ))}
        </dl>
      </section>
      <section>
        <h2>{t('overview.byMethod')}</h2>
        <div className="bars">
          {METHODS.map((method) => (
            <Fragment key={method}>
              <span>{word('method', method)}</span>
              <span
                className="bar"
                style={{ width: `${(overview.by_method[method] / most) * 100}%` }}
                aria-hidden
              />
              <b>{number(overview.by_method[method])}</b>
            </Fragment>
          ))}
        </div>
      </section>
      <section>
        <h2>{t('overview.byGovernorate')}</h2>
        <Table
          label={t('overview.byGovernorate')}
          rows={overview.by_governorate}
          rowKey={(row) => row.code}
          columns={[
            {
              head: t('col.governorate'),
              cell: (row) => (
                <Link to={`/offers?governorate=${row.code}`}>
                  <Governorate code={row.code} />
                </Link>
              ),
            },
            { head: t('overview.active'), className: 'number', cell: (row) => number(row.active) },
            { head: t('overview.week'), className: 'number', cell: (row) => number(row.completed_7d) },
          ]}
        />
      </section>
    </>
  );
}
