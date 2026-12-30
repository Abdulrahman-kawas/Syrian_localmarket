import { useMutation, useQueryClient } from '@tanstack/react-query';
import { Link } from 'react-router';
import { api } from '../api/endpoints';
import { REPORT_STATUSES, type AdminReport, type ReportStatus } from '../api/types';
import { useI18n } from '../i18n';
import { Code, PersonName } from './parts';

/** `here`: shown on the trace of its own offer, so the way there is left out. */
export function ReportCard({ report, here = false }: { report: AdminReport; here?: boolean }) {
  const { t, word, time, error } = useI18n();
  const queries = useQueryClient();
  const save = useMutation({
    mutationFn: (body: { status: ReportStatus; admin_note: string }) => api.updateReport(report.id, body),
    onSuccess: () => queries.invalidateQueries(),
  });
  const { reporter } = report;
  const trace = report.claim_id
    ? `/trace/claim/${report.claim_id}`
    : report.listing_id
      ? `/trace/listing/${report.listing_id}`
      : null;
  return (
    <section className="report">
      <div className="head">
        <h3>{word('report', report.kind)}</h3>
        <span className="tag">{word('reportStatus', report.status)}</span>
        <span className="soft end">{time(report.created_at)}</span>
      </div>
      <p>
        {report.listing_title ? <bdi>{report.listing_title}</bdi> : null} <Code>{report.record_no}</Code>
      </p>
      {report.note ? <p className="note">{report.note}</p> : null}
      {report.images.length ? (
        <div className="photos">
          {report.images.map((image) => (
            <a key={image.id} href={image.w1280} target="_blank" rel="noreferrer">
              <img src={image.w240} alt={t('reports.photo')} loading="lazy" />
            </a>
          ))}
        </div>
      ) : null}
      <p className="soft">
        {`${t('reports.reporter')}: `}
        {reporter ? (
          <PersonName
            person={{
              user_id: reporter.id,
              name: `${reporter.first_name} ${reporter.last_name}`.trim(),
              phone: reporter.phone,
            }}
          />
        ) : (
          t('reports.system')
        )}
      </p>
      <form
        className="filters"
        onSubmit={(event) => {
          event.preventDefault();
          const values = new FormData(event.currentTarget);
          save.mutate({
            status: String(values.get('status')) as ReportStatus,
            admin_note: String(values.get('admin_note')).trim(),
          });
        }}
      >
        <label className="field">
          {t('col.status')}
          <select key={report.status} name="status" defaultValue={report.status}>
            {REPORT_STATUSES.map((status) => (
              <option key={status} value={status}>
                {word('reportStatus', status)}
              </option>
            ))}
          </select>
        </label>
        <label className="field grow">
          {t('reports.adminNote')}
          <input name="admin_note" defaultValue={report.admin_note ?? ''} maxLength={2000} />
        </label>
        <button type="submit" disabled={save.isPending}>
          {t(save.isPending ? 'common.loading' : 'common.save')}
        </button>
        {trace && !here ? (
          <Link className="button" to={trace}>
            {t('reports.openTrace')}
          </Link>
        ) : null}
        {save.isSuccess ? (
          <span role="status" className="ok">
            {t('act.done')}
          </span>
        ) : null}
      </form>
      {save.error ? (
        <p role="alert" className="note danger">
          {error(save.error)}
        </p>
      ) : null}
    </section>
  );
}
