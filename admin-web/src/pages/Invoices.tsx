import { Link } from 'react-router';
import { api } from '../api/endpoints';
import type { Invoice } from '../api/types';
import { useI18n } from '../i18n';
import { TextFilter, useFilter } from '../ui/Filters';
import { Code, More, State, Table } from '../ui/parts';
import { usePages } from '../ui/usePages';

/** Read only: a sheet that is out cannot be changed, only the handover behind it can end. */
export function InvoicesPage() {
  const { t, word, time } = useI18n();
  const [q] = useFilter('q');
  const query = usePages('invoices', api.invoices, { q });
  return (
    <>
      <h1>{t('nav.invoices')}</h1>
      <TextFilter hint={t('invoices.hint')} />
      <State query={query} />
      {query.isSuccess ? (
        <Table
          label={t('nav.invoices')}
          rows={query.rows}
          rowKey={(row) => row.id}
          columns={[
            {
              head: t('col.number'),
              cell: (row) => (
                <>
                  {word('document', row.document)} <Code>{row.number}</Code>
                </>
              ),
            },
            {
              head: t('col.giver'),
              cell: (row) => (
                <Link to={`/providers/${row.seller.id}`}>
                  <bdi>{row.seller.name}</bdi>
                </Link>
              ),
            },
            { head: t('col.taker'), cell: (row) => <bdi>{row.buyer_name}</bdi> },
            { head: t('col.title'), cell: (row) => <What row={row} /> },
            { head: t('col.total'), className: 'number', cell: (row) => <Total row={row} /> },
            { head: t('col.when'), cell: (row) => time(row.issued_at) },
            { head: t('col.status'), cell: (row) => <Standing row={row} /> },
            { head: t('col.pulls'), cell: (row) => <Pulls row={row} /> },
            { head: t('col.code'), cell: (row) => <Code>{row.code}</Code> },
          ]}
        />
      ) : null}
      <More query={query} />
    </>
  );
}

function What({ row }: { row: Invoice }) {
  const { t } = useI18n();
  const what = <bdi>{row.title}</bdi>;
  if (row.claim_id) return <Link to={`/trace/claim/${row.claim_id}`}>{what}</Link>;
  return (
    <>
      {what} <span className="soft">{t('invoices.paid')}</span>
    </>
  );
}

function Total({ row }: { row: Invoice }) {
  const { number } = useI18n();
  return <>{number(Number(row.total))}</>;
}

function Standing({ row }: { row: Invoice }) {
  const { t, word, time } = useI18n();
  if (!row.voided_at) return <>{t('invoices.good')}</>;
  return (
    <span className="danger">
      {word('void', row.void_reason ?? 'disputed')} · {time(row.voided_at)}
    </span>
  );
}

/** Who took the sheet out and when, the newest first. */
function Pulls({ row }: { row: Invoice }) {
  const { t, number, time } = useI18n();
  if (row.pulls.length === 0) return <>{t('common.none')}</>;
  return (
    <details>
      <summary>{number(row.pulls_count)}</summary>
      <ul>
        {row.pulls.map((pull) => (
          <li key={`${pull.at}${pull.name}${pull.lang}`}>
            <bdi>{pull.name}</bdi> · {time(pull.at)} · {pull.lang}
          </li>
        ))}
      </ul>
    </details>
  );
}
