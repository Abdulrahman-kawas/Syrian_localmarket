import { Link } from 'react-router';
import { api } from '../api/endpoints';
import type { AuditRow } from '../api/types';
import { useI18n } from '../i18n';
import { Code, More, State, Table } from '../ui/parts';
import { usePages } from '../ui/usePages';

const PLACE: Record<string, string> = {
  claim: '/trace/claim/',
  listing: '/trace/listing/',
  user: '/people/',
  provider: '/providers/',
};

/** Read only on purpose: the admins' own actions cannot be tidied up from here. */
export function AuditPage() {
  const { t, word, time } = useI18n();
  const query = usePages('audit', api.audit);
  return (
    <>
      <h1>{t('nav.audit')}</h1>
      <State query={query} />
      {query.isSuccess ? (
        <Table
          label={t('nav.audit')}
          rows={query.rows}
          rowKey={(row) => row.id}
          columns={[
            { head: t('col.when'), cell: (row) => time(row.created_at) },
            { head: t('col.by'), cell: (row) => <bdi>{row.admin_name}</bdi> },
            { head: t('col.action'), cell: (row) => word('audit', row.action) },
            { head: t('col.target'), cell: (row) => <Target row={row} /> },
            { head: t('col.note'), className: 'long', cell: (row) => <bdi>{row.note}</bdi> },
          ]}
        />
      ) : null}
      <More query={query} />
    </>
  );
}

function Target({ row }: { row: AuditRow }) {
  const { word } = useI18n();
  const place = PLACE[row.target_type];
  const name = word('target', row.target_type);
  if (!place || !row.target_id) return <>{name}</>;
  return (
    <Link to={place + row.target_id}>
      {name} <Code>{row.target_id.slice(0, 8)}</Code>
    </Link>
  );
}
