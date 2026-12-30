import { useQuery } from '@tanstack/react-query';
import { Link, Navigate, useSearchParams } from 'react-router';
import { api } from '../api/endpoints';
import type { HitType } from '../api/types';
import { useI18n } from '../i18n';
import { State, Table } from '../ui/parts';

const PLACE: Record<HitType, string> = {
  claim: '/trace/claim/',
  listing: '/trace/listing/',
  user: '/people/',
  provider: '/providers/',
};

export function SearchPage() {
  const { t } = useI18n();
  const [params] = useSearchParams();
  const q = (params.get('q') ?? '').trim();
  const query = useQuery({ queryKey: ['search', q], queryFn: () => api.search(q), enabled: q.length >= 2 });
  const hits = query.data;
  if (q.length < 2) return <p>{t('search.short')}</p>;
  // A record number names one handover: no list in between.
  const only = hits?.length === 1 ? hits[0] : undefined;
  if (only) return <Navigate to={PLACE[only.type] + only.id} replace />;
  return (
    <>
      <h1>{t('search.title', { q })}</h1>
      <State query={query} />
      {hits ? (
        <Table
          label={t('search.title', { q })}
          empty={t('search.none')}
          rows={hits}
          rowKey={(hit) => hit.type + hit.id}
          columns={[
            { head: t('col.kind'), cell: (hit) => t(`hit.${hit.type}`) },
            {
              head: t('col.name'),
              cell: (hit) => (
                <Link to={PLACE[hit.type] + hit.id}>
                  <bdi>{hit.title}</bdi>
                </Link>
              ),
            },
            { head: t('col.note'), cell: (hit) => <bdi>{hit.subtitle}</bdi> },
          ]}
        />
      ) : null}
    </>
  );
}
