import { useQuery } from '@tanstack/react-query';
import { Link, useParams } from 'react-router';
import { api } from '../api/endpoints';
import type { AdminUser } from '../api/types';
import { useI18n } from '../i18n';
import { Act } from '../ui/Act';
import { EventHistory } from '../ui/EventHistory';
import { GovernorateFilter, SelectFilter, TextFilter, useFilter } from '../ui/Filters';
import {
  Alias,
  Code,
  Facts,
  Governorate,
  More,
  PersonName,
  personOf,
  State,
  Table,
  Verified,
} from '../ui/parts';
import { usePages } from '../ui/usePages';

const fullName = (user: AdminUser) => `${user.first_name} ${user.last_name}`.trim();
const account = (user: AdminUser) => (user.suspended ? 'suspended' : 'active');

export function UsersPage() {
  const { t, word, time } = useI18n();
  const [q] = useFilter('q');
  const [status] = useFilter('status');
  const [governorate] = useFilter('governorate');
  const query = usePages('users', api.users, { q, status, governorate });
  return (
    <>
      <h1>{t('nav.users')}</h1>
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
          label={t('nav.users')}
          rows={query.rows}
          rowKey={(row) => row.id}
          columns={[
            {
              head: t('col.name'),
              cell: (row) => <PersonName person={personOf(row)} />,
            },
            { head: t('checks.verified'), cell: (row) => <Verified on={row.verified} /> },
            { head: t('col.phone'), cell: (row) => <Code>{row.phone}</Code> },
            { head: t('col.governorate'), cell: (row) => <Governorate code={row.governorate} /> },
            { head: t('col.since'), cell: (row) => time(row.created_at) },
            {
              head: t('col.status'),
              cell: (row) => (
                <span className={row.suspended ? 'danger' : undefined}>
                  {row.role === 'admin' ? word('role', 'admin') : word('account', account(row))}
                </span>
              ),
            },
          ]}
        />
      ) : null}
      <More query={query} />
    </>
  );
}

export function UserPage() {
  const { t, word, time, number } = useI18n();
  const { id = '' } = useParams();
  const query = useQuery({ queryKey: ['user', id], queryFn: () => api.user(id) });
  const user = query.data;
  if (!user) return <State query={query} />;
  return (
    <>
      <div className="head">
        <h1>
          {fullName(user) || t('common.deleted')}
          <Alias alias={user.alias} />
        </h1>
        <Governorate code={user.governorate} />
        <Verified on={user.verified} />
        {user.role === 'admin' ? null : (
          <div className="row end">
            {user.verified ? (
              <Act
                label="act.unverify"
                body="act.unverify.body"
                fields="reason"
                run={({ reason }) => api.unverify('users', id, reason)}
              />
            ) : null}
            <Act
              label={user.suspended ? 'act.unsuspend' : 'act.suspend'}
              body={user.suspended ? 'act.unsuspend.body' : 'act.suspend.body'}
              danger={!user.suspended}
              fields="reason"
              run={({ reason }) => api.suspend('users', id, !user.suspended, reason)}
            />
          </div>
        )}
      </div>
      <Facts
        facts={[
          [
            t('col.phone'),
            <span key="p">
              <Code>{user.phone ?? t('common.none')}</Code>{' '}
              <span className={user.phone_verified ? 'ok' : 'urgent'}>
                {t(user.phone_verified ? 'users.verified' : 'users.unverified')}
              </span>
            </span>,
          ],
          user.email !== null && [t('col.email'), <Code key="e">{user.email}</Code>],
          [
            t('col.status'),
            <span key="s" className={user.suspended ? 'danger' : undefined}>
              {word('account', account(user))}
            </span>,
          ],
          [t('col.since'), time(user.created_at)],
          [t('users.handovers'), number(user.completed_handovers)],
          [t('users.pickups'), number(user.completed_pickups)],
          [t('users.noShows'), number(user.no_shows_30d)],
          [t('users.against'), number(user.reports_against)],
          [t('users.by'), number(user.reports_by)],
          user.providers.length > 0 && [
            t('users.providers'),
            <span key="v" className="row">
              {user.providers.map((provider) => (
                <span key={provider.id}>
                  <Link to={`/providers/${provider.id}`}>{provider.name ?? word('kind', provider.kind)}</Link>{' '}
                  <span className="soft">{word('role', provider.role)}</span>
                </span>
              ))}
            </span>,
          ],
        ]}
      />
      <EventHistory title={t('users.events')} by={{ user_id: id }} />
    </>
  );
}
