import { api } from '../api/endpoints';
import { REPORT_KINDS, REPORT_STATUSES } from '../api/types';
import { useI18n } from '../i18n';
import { SelectFilter, useFilter } from '../ui/Filters';
import { More, State } from '../ui/parts';
import { ReportCard } from '../ui/ReportCard';
import { usePages } from '../ui/usePages';

export function ReportsPage() {
  const { t, word } = useI18n();
  const [status] = useFilter('status');
  const [kind] = useFilter('kind');
  const query = usePages('reports', api.reports, { status, kind });
  return (
    <>
      <h1>{t('nav.reports')}</h1>
      <div className="filters">
        <SelectFilter
          name="status"
          label={t('col.status')}
          options={REPORT_STATUSES.map((value) => [value, word('reportStatus', value)] as const)}
        />
        <SelectFilter
          name="kind"
          label={t('col.kind')}
          options={REPORT_KINDS.map((value) => [value, word('report', value)] as const)}
        />
      </div>
      <State query={query} />
      {query.isSuccess && query.rows.length === 0 ? <p className="soft">{t('common.empty')}</p> : null}
      {query.rows.map((report) => (
        <ReportCard key={report.id} report={report} />
      ))}
      <More query={query} />
    </>
  );
}
