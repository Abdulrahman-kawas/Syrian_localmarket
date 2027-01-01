import { Link, useParams } from 'react-router';
import { useQuery } from '@tanstack/react-query';
import { api } from '../api/endpoints';
import type { AdminProvider } from '../api/types';
import { useI18n } from '../i18n';
import { Act } from '../ui/Act';
import { EventHistory } from '../ui/EventHistory';
import { GovernorateFilter, SelectFilter, TextFilter, useFilter } from '../ui/Filters';
import { Code, Facts, Governorate, More, State, Table, Verified } from '../ui/parts';
import { usePages } from '../ui/usePages';

export function ProvidersPage() {
  const { t, word, time, number } = useI18n();
  const [status] = useFilter('status');
  const [governorate] = useFilter('governorate');
  const [q] = useFilter('q');
  const query = usePages('providers', api.providers, { status, governorate, q });
  return (
    <>
      <h1>{t('nav.providers')}</h1>
      <TextFilter>
        <SelectFilter
          name="status"
          label={t('col.status')}
          options={(['active', 'suspended'] as const).map(
            (value) => [value, word('account', value)] as const,
          )}
        />
        <GovernorateFilter />
      </TextFilter>
      <State query={query} />
      {query.isSuccess ? (
        <Table
          label={t('nav.providers')}
          rows={query.rows}
          rowKey={(row) => row.id}
          columns={[
            {
              head: t('col.name'),
              cell: (row) => (
                <Link to={`/providers/${row.id}`}>
                  <bdi>{row.name ?? word('kind', row.kind)}</bdi>
                </Link>
              ),
            },
            { head: t('col.kind'), cell: (row) => word('kind', row.kind) },
            { head: t('checks.verified'), cell: (row) => <Verified on={row.trust.verified} /> },
            { head: t('col.governorate'), cell: (row) => <Governorate code={row.governorate} /> },
            { head: t('col.phone'), cell: (row) => <Code>{row.phone}</Code> },
            { head: t('col.handovers'), className: 'number', cell: (row) => number(row.handovers_count) },
            { head: t('col.since'), cell: (row) => time(row.member_since) },
            { head: t('col.status'), cell: (row) => <Account provider={row} /> },
          ]}
        />
      ) : null}
      <More query={query} />
    </>
  );
}

const Account = ({ provider }: { provider: AdminProvider }) => {
  const { word } = useI18n();
  return (
    <span className={provider.status === 'suspended' ? 'danger' : undefined}>
      {word('account', provider.status)}
    </span>
  );
};

export function ProviderPage() {
  const { t, word, time, number } = useI18n();
  const { id = '' } = useParams();
  const query = useQuery({ queryKey: ['provider', id], queryFn: () => api.provider(id) });
  const provider = query.data;
  if (!provider) return <State query={query} />;
  const suspended = provider.status === 'suspended';
  return (
    <>
      <div className="head">
        <h1>
          <bdi>{provider.name ?? word('kind', provider.kind)}</bdi>
        </h1>
        <Governorate code={provider.governorate} />
        <Verified on={provider.trust.verified} />
        <div className="row end">
          {provider.trust.verified && provider.kind !== 'individual' ? (
            <Act
              label="act.unverify"
              body="act.unverify.body"
              fields="reason"
              run={({ reason }) => api.unverify('providers', id, reason)}
            />
          ) : null}
          <Act
            label={suspended ? 'act.unsuspend' : 'act.suspend'}
            body={suspended ? 'act.unsuspend.body' : 'act.suspend.body'}
            danger={!suspended}
            fields="reason"
            run={({ reason }) => api.suspend('providers', id, !suspended, reason)}
          />
        </div>
      </div>
      <Facts
        facts={[
          [t('col.kind'), word('kind', provider.kind)],
          [t('col.status'), <Account key="s" provider={provider} />],
          [
            t('providers.owner'),
            <Link key="o" to={`/people/${provider.owner_id}`}>
              {t('hit.user')}
            </Link>,
          ],
          provider.verify_pending === true && [
            t('nav.checks'),
            <Link key="c" to="/checks">
              {t('checks.waiting')}
            </Link>,
          ],
          provider.verify_by !== null && [t('checks.verifyBy'), time(provider.verify_by)],
          provider.phone !== null && [t('col.phone'), <Code key="p">{provider.phone}</Code>],
          [t('col.handovers'), number(provider.handovers_count)],
          [t('col.since'), time(provider.member_since)],
        ]}
      />
      <EventHistory title={t('providers.events')} by={{ provider_id: id }} />
    </>
  );
}
