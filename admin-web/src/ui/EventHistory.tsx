import { api } from '../api/endpoints';
import { useI18n } from '../i18n';
import { EventTable } from './EventTable';
import { useFilter } from './Filters';
import { More, State } from './parts';
import { usePages } from './usePages';

/** Every line of the record that names this person or this shop. Days are days in Damascus, UTC+3 all year. */
export function EventHistory({
  title,
  by,
}: {
  title: string;
  by: { user_id: string } | { provider_id: string };
}) {
  const { t } = useI18n();
  const [from, setFrom] = useFilter('from');
  const [to, setTo] = useFilter('to');
  const query = usePages('events', api.events, {
    ...by,
    from: from && `${from}T00:00:00+03:00`,
    to: to && `${to}T23:59:59.999+03:00`,
  });
  return (
    <section>
      <h2>{title}</h2>
      <div className="filters">
        <label className="field">
          {t('events.from')}
          <input
            type="date"
            value={from}
            max={to || undefined}
            onChange={(event) => setFrom(event.target.value)}
          />
        </label>
        <label className="field">
          {t('events.to')}
          <input
            type="date"
            value={to}
            min={from || undefined}
            onChange={(event) => setTo(event.target.value)}
          />
        </label>
      </div>
      <State query={query} />
      {query.isSuccess ? <EventTable label={title} events={query.rows} links /> : null}
      <More query={query} />
    </section>
  );
}
