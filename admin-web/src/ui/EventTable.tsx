import type { CustodyEvent, ReportKind } from '../api/types';
import { useI18n } from '../i18n';
import { Code, PersonName, Table } from './parts';
import { Link } from 'react-router';

interface EventTableProps {
  label: string;
  events: readonly CustodyEvent[];
  /** Off on the page that already is this record. */
  links?: boolean;
}

export function EventTable({ label, events, links = false }: EventTableProps) {
  const { t, word, time } = useI18n();
  return (
    <Table
      label={label}
      rows={events}
      rowKey={(event) => event.id}
      columns={[
        { head: t('col.when'), cell: (event) => time(event.occurred_at) },
        {
          head: t('col.event'),
          cell: (event) => (
            <span className={TONE[event.event]}>
              <b>{word('event', event.event)}</b>
              {event.method ? <span className="soft"> {word('method', event.method)}</span> : null}
            </span>
          ),
        },
        {
          head: t('col.by'),
          cell: (event) => (event.actor ? <PersonName person={event.actor} /> : t('reports.system')),
        },
        {
          head: t('trace.record'),
          cell: (event) =>
            event.claim_id && links ? (
              <Link to={`/trace/claim/${event.claim_id}`}>
                <Code>{event.record_no}</Code>
              </Link>
            ) : (
              <Code>{event.record_no}</Code>
            ),
        },
        { head: t('col.note'), className: 'long', cell: (event) => <Detail event={event} /> },
      ]}
    />
  );
}

const TONE: Record<string, string> = {
  handed_over: 'ok',
  confirmed: 'ok',
  proof_failed: 'urgent',
  giver_absent: 'urgent',
  disputed: 'danger',
  reported: 'danger',
  frozen: 'danger',
  late_proof_conflict: 'danger',
};

/** What an event carries besides its columns. Kinds of report get their words; free text is shown as written. */
function Detail({ event }: { event: CustodyEvent }) {
  const { t, word } = useI18n();
  const { kind, reason, note, people, company, ref } = event.detail as Record<
    string,
    string | number | undefined
  >;
  const parts = [
    kind && event.event === 'reported' ? word('report', String(kind) as ReportKind) : null,
    kind && event.event === 'takers_notified' ? word('notice', String(kind)) : null,
    reason ? word('reason', String(reason)) : null,
    company,
    ref,
    note,
    people === undefined ? null : t('act.notified', { n: Number(people) }),
  ].filter(Boolean);
  return <>{parts.join('، ')}</>;
}
