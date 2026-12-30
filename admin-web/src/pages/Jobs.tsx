import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../api/endpoints';
import { useI18n } from '../i18n';
import { Code, State, Table } from '../ui/parts';

export function JobsPage() {
  const { t } = useI18n();
  return (
    <>
      <h1>{t('nav.jobs')}</h1>
      <JobList state="dead" />
      <JobList state="due" />
    </>
  );
}

function JobList({ state }: { state: 'dead' | 'due' }) {
  const { t, time, number, error } = useI18n();
  const queries = useQueryClient();
  const query = useQuery({ queryKey: ['jobs', state], queryFn: () => api.jobs(state) });
  const retry = useMutation({ mutationFn: api.retryJob, onSuccess: () => queries.invalidateQueries() });
  return (
    <section>
      <h2>{t(`jobs.${state}`)}</h2>
      <State query={query} />
      {retry.error ? (
        <p role="alert" className="note danger">
          {error(retry.error)}
        </p>
      ) : null}
      {query.data ? (
        <Table
          label={t(`jobs.${state}`)}
          empty={t('jobs.none')}
          rows={query.data}
          rowKey={(job) => job.id}
          columns={[
            { head: t('col.kind'), cell: (job) => <Code>{job.kind}</Code> },
            { head: t('col.when'), cell: (job) => time(job.run_at) },
            { head: t('col.attempts'), className: 'number', cell: (job) => number(job.attempts) },
            { head: t('col.error'), className: 'long', cell: (job) => <Code>{job.last_error}</Code> },
            ...(state === 'dead'
              ? [
                  {
                    head: t('col.action'),
                    cell: (job: { id: number }) => (
                      <button type="button" disabled={retry.isPending} onClick={() => retry.mutate(job.id)}>
                        {t('jobs.retry')}
                      </button>
                    ),
                  },
                ]
              : []),
          ]}
        />
      ) : null}
    </section>
  );
}
