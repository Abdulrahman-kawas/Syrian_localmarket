import { useState } from 'react';
import { useI18n } from '../i18n';
import { Table } from './parts';

export interface Point {
  key: string;
  /** In the line above the chart and in the table: "18:00". */
  label: string;
  /** Under the column, where there is room for it. */
  tick?: string;
  value: number;
}

/** One measure over time. The line above it says the column under the finger, and the highest one otherwise;
 *  the same numbers stand in a table below. */
export function Columns({ title, unit, points }: { title: string; unit: string; points: readonly Point[] }) {
  const { t, number } = useI18n();
  const [over, setOver] = useState<string | null>(null);
  const top = points.reduce<Point | null>((best, p) => (best && best.value >= p.value ? best : p), null);
  if (!top || top.value === 0) return <p className="soft">{t('market.nothing')}</p>;
  const shown = points.find((point) => point.key === over) ?? top;
  return (
    <figure className="chart">
      <figcaption>
        <b>{`${shown.label}: ${number(shown.value)}`}</b>
        <span className="soft">{shown === top ? ` ${t('market.highest')}` : null}</span>
      </figcaption>
      <div className="columns" aria-hidden onPointerLeave={() => setOver(null)}>
        {points.map((point) => (
          <div
            key={point.key}
            className={point === shown ? 'column on' : 'column'}
            onPointerEnter={() => setOver(point.key)}
          >
            <span className="rail">
              <span style={{ height: `${(point.value / top.value) * 100}%` }} />
            </span>
            <small>{point.tick}</small>
          </div>
        ))}
      </div>
      <details>
        <summary>{t('market.asTable')}</summary>
        <Table
          label={title}
          rows={points}
          rowKey={(point) => point.key}
          columns={[
            { head: t('col.when'), cell: (point) => point.label },
            { head: unit, className: 'number', cell: (point) => number(point.value) },
          ]}
        />
      </details>
    </figure>
  );
}
