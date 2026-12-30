import { useMutation, useQuery } from '@tanstack/react-query';
import { useState } from 'react';
import { ApiError } from '../api/client';
import { api } from '../api/endpoints';
import { EXPORT_GROUPS, type ExportGroup, type Insights } from '../api/types';
import { useI18n } from '../i18n';
import { addDays, closedMonths, dayOf, spread } from '../lib/dates';
import { saveFile } from '../lib/saveFile';
import { Columns } from '../ui/Columns';
import { CategoryFilter, GovernorateFilter, useFilter } from '../ui/Filters';
import { Code, Governorate, State, Table } from '../ui/parts';

const MONTHS = 24;

/** What sells where, for how much and when, and what people looked for in vain. Nobody's name is in it. */
export function MarketPage() {
  const { t } = useI18n();
  const [today] = useState(() => dayOf(new Date()));
  const [askedFrom, setFrom] = useFilter('from');
  const [askedTo, setTo] = useFilter('to');
  const [governorate] = useFilter('governorate');
  const [category] = useFilter('category');
  const from = askedFrom || addDays(today, -29);
  const to = askedTo || today;
  const query = useQuery({
    queryKey: ['insights', from, to, governorate, category],
    queryFn: () => api.insights({ from, to, governorate, category }),
    enabled: from <= to,
    placeholderData: (before) => before,
  });
  return (
    <>
      <h1>{t('nav.market')}</h1>
      <p className="soft">{t('market.about')}</p>
      <div className="filters">
        <label className="field">
          {t('events.from')}
          <input type="date" value={from} max={to} onChange={(event) => setFrom(event.target.value)} />
        </label>
        <label className="field">
          {t('events.to')}
          <input
            type="date"
            value={to}
            min={from}
            max={today}
            onChange={(event) => setTo(event.target.value)}
          />
        </label>
        <GovernorateFilter />
        <CategoryFilter />
      </div>
      <State query={query} />
      {query.data ? <Figures insights={query.data} from={from} to={to} /> : null}
      <Export today={today} />
    </>
  );
}

function Figures({ insights, from, to }: { insights: Insights; from: string; to: string }) {
  const { t, word, number, day, language } = useI18n();
  if (insights.rows === 0 && insights.unmet_searches.length === 0) {
    return <p className="note">{t('market.empty')}</p>;
  }
  const { step, bars } = spread(from, to, insights.by_day);
  const every = Math.ceil(bars.length / 6);
  const hours = Array.from({ length: 24 }, (_, hour) => ({
    hour,
    handovers: insights.by_hour.find((row) => row.hour === hour)?.handovers ?? 0,
  }));
  return (
    <>
      <p>
        <b>{t('market.rows', { n: insights.rows })}</b>
      </p>
      <section>
        <h2>{t('market.products')}</h2>
        <Table
          label={t('market.products')}
          rows={insights.products}
          rowKey={(row) => row.product?.id ?? row.category}
          columns={[
            {
              head: t('col.name'),
              cell: (row) =>
                row.product ? (
                  <bdi>{language === 'ar' ? row.product.name_ar : row.product.name_en}</bdi>
                ) : (
                  <span className="soft">{t('market.noProduct')}</span>
                ),
            },
            { head: t('col.category'), cell: (row) => word('category', row.category) },
            { head: t('market.offers'), className: 'number', cell: (row) => number(row.offers) },
            { head: t('col.handovers'), className: 'number', cell: (row) => number(row.handovers) },
            { head: t('market.sold'), className: 'number', cell: (row) => <Part of={row} /> },
            {
              head: t('market.price'),
              className: 'number',
              cell: (row) => (row.average_price === null ? '' : number(Number(row.average_price))),
            },
            {
              head: t('market.discount'),
              className: 'number',
              cell: (row) => (row.average_discount === null ? '' : <Code>{`${row.average_discount}%`}</Code>),
            },
          ]}
        />
      </section>
      <section>
        <h2>{t('market.unmet')}</h2>
        <p className="soft">{t('market.unmetHint')}</p>
        <Table
          label={t('market.unmet')}
          rows={insights.unmet_searches}
          rowKey={(row) => `${row.words} ${row.governorate}`}
          columns={[
            { head: t('market.words'), cell: (row) => <bdi>{row.words}</bdi> },
            {
              head: t('col.governorate'),
              cell: (row) => (row.governorate ? <Governorate code={row.governorate} /> : ''),
            },
            { head: t('market.unmetTimes'), className: 'number', cell: (row) => number(row.unmet) },
            { head: t('market.asked'), className: 'number', cell: (row) => number(row.asked) },
          ]}
        />
      </section>
      <section>
        <h2>{t('market.areas')}</h2>
        <Table
          label={t('market.areas')}
          rows={insights.by_area}
          rowKey={(row) => row.governorate + row.area.name_en}
          columns={[
            { head: t('col.governorate'), cell: (row) => <Governorate code={row.governorate} /> },
            {
              head: t('market.area'),
              cell: (row) => <bdi>{language === 'ar' ? row.area.name_ar : row.area.name_en}</bdi>,
            },
            { head: t('market.offers'), className: 'number', cell: (row) => number(row.offers) },
            { head: t('market.sold'), className: 'number', cell: (row) => <Part of={row} /> },
          ]}
        />
      </section>
      <section>
        <h2>{t(step === 7 ? 'market.weeks' : 'market.days')}</h2>
        <Columns
          title={t(step === 7 ? 'market.weeks' : 'market.days')}
          unit={t('market.handed')}
          points={bars.map((bar, n) => ({
            key: bar.day,
            label: day(bar.day),
            tick: n % every === 0 ? day(bar.day, true) : undefined,
            value: bar.handed,
          }))}
        />
      </section>
      <section>
        <h2>{t('market.hours')}</h2>
        <p className="soft">{t('market.hoursHint')}</p>
        <Columns
          title={t('market.hours')}
          unit={t('col.handovers')}
          points={hours.map(({ hour, handovers }) => ({
            key: String(hour),
            label: `${hour}:00`,
            tick: hour % 6 === 0 ? `${hour}:00` : undefined,
            value: handovers,
          }))}
        />
      </section>
    </>
  );
}

/** Follows the direction of the page, as the words above it do. */
const Part = ({ of }: { of: { handed: number; quantity: number } }) => {
  const { number } = useI18n();
  return <>{`${number(of.handed)} / ${number(of.quantity)}`}</>;
};

function Export({ today }: { today: string }) {
  const { t, word, month, error } = useI18n();
  const months = closedMonths(today, MONTHS);
  const save = useMutation({
    mutationFn: async (values: FormData) => {
      const range = [values.get('first'), values.get('last')].map(String).sort();
      const from = months.find((item) => item.key === range[0])?.from ?? '';
      const to = months.find((item) => item.key === range[1])?.to ?? '';
      const group = String(values.get('group')) as ExportGroup;
      const text = await api.exportMarket({ from, to, group });
      // Reading the answer drops the mark at its start, by which Excel knows that this is Arabic.
      saveFile(`market-${group}-${range.join('-')}.csv`, 'text/csv', `\uFEFF${text}`);
    },
  });
  const unclosed = save.error instanceof ApiError && save.error.details.field === 'from';
  const choices = months.map((item) => (
    <option key={item.key} value={item.key}>
      {month(item.from)}
    </option>
  ));
  return (
    <section>
      <h2>{t('market.export')}</h2>
      <p>{t('market.exportOther')}</p>
      <p className="soft">{t('market.exportMonths')}</p>
      <form
        className="filters"
        onSubmit={(event) => {
          event.preventDefault();
          save.mutate(new FormData(event.currentTarget));
        }}
      >
        <label className="field">
          {t('market.firstMonth')}
          <select name="first">{choices}</select>
        </label>
        <label className="field">
          {t('market.lastMonth')}
          <select name="last">{choices}</select>
        </label>
        <label className="field">
          {t('market.group')}
          <select name="group">
            {EXPORT_GROUPS.map((group) => (
              <option key={group} value={group}>
                {word('group', group)}
              </option>
            ))}
          </select>
        </label>
        <button type="submit" className="main" disabled={save.isPending}>
          {t(save.isPending ? 'common.loading' : 'trace.exportCsv')}
        </button>
      </form>
      {save.error ? (
        <p role="alert" className="note danger">
          {unclosed ? t('market.noMonth') : error(save.error)}
        </p>
      ) : null}
    </section>
  );
}
