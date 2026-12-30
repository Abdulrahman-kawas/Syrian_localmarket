import { Link } from 'react-router';
import { api } from '../api/endpoints';
import { LISTING_STATUSES } from '../api/types';
import { useI18n } from '../i18n';
import { GovernorateFilter, SelectFilter, TextFilter, useFilter } from '../ui/Filters';
import { Code, Governorate, More, State, Table } from '../ui/parts';
import { usePages } from '../ui/usePages';

export function ListingsPage() {
  const { t, word, time } = useI18n();
  const [status] = useFilter('status');
  const [governorate] = useFilter('governorate');
  const [q] = useFilter('q');
  const query = usePages('listings', api.listings, { status, governorate, q });
  return (
    <>
      <h1>{t('nav.listings')}</h1>
      <TextFilter>
        <SelectFilter
          name="status"
          label={t('col.status')}
          options={LISTING_STATUSES.map((value) => [value, word('listingStatus', value)] as const)}
        />
        <GovernorateFilter />
      </TextFilter>
      <State query={query} />
      {query.isSuccess ? (
        <Table
          label={t('nav.listings')}
          rows={query.rows}
          rowKey={(row) => row.id}
          columns={[
            {
              head: t('col.title'),
              cell: (row) => (
                <Link to={`/trace/listing/${row.id}`}>
                  <bdi>{row.title}</bdi>
                </Link>
              ),
            },
            { head: t('col.kind'), cell: (row) => word('offer', row.offer_type) },
            {
              head: t('col.giver'),
              cell: (row) => <bdi>{row.provider.name ?? word('kind', row.provider.kind)}</bdi>,
            },
            { head: t('col.governorate'), cell: (row) => <Governorate code={row.governorate} /> },
            { head: t('col.status'), cell: (row) => word('listingStatus', row.status) },
            {
              head: t('col.left'),
              cell: (row) => (
                <Code>{`${row.quantity_available} / ${row.quantity_reserved} / ${row.quantity_handed}`}</Code>
              ),
            },
            { head: t('col.until'), cell: (row) => time(row.pickup_end) },
          ]}
        />
      ) : null}
      <More query={query} />
    </>
  );
}
