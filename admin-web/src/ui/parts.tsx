import type { UseInfiniteQueryResult } from '@tanstack/react-query';
import type { CSSProperties, ReactNode } from 'react';
import { Link } from 'react-router';
import type { AdminUser, Image, Person } from '../api/types';
import { GOVERNORATES } from '../governorates';
import { useI18n } from '../i18n';

/** Numbers and codes, kept left to right. */
export const Code = ({ children }: { children: ReactNode }) => (
  <bdi dir="ltr" className="ltr">
    {children}
  </bdi>
);

export function Governorate({ code }: { code: string | null }) {
  const { governorate } = useI18n();
  const tag = GOVERNORATES.find((item) => item.code === code)?.tag;
  if (!tag) return <>{governorate(code)}</>;
  return (
    <span className="tag place" style={{ '--tag': tag } as CSSProperties}>
      {governorate(code)}
    </span>
  );
}

export function PersonName({ person }: { person: Person | null }) {
  const { t } = useI18n();
  if (!person) return <>{t('trace.unknown')}</>;
  const name = person.name || t('common.deleted');
  return (
    <>
      {person.user_id ? <Link to={`/people/${person.user_id}`}>{name}</Link> : name}
      <Alias alias={person.alias} />
    </>
  );
}

export const personOf = (user: AdminUser): Person => ({
  user_id: user.id,
  name: `${user.first_name} ${user.last_name}`.trim(),
  alias: user.alias,
  phone: user.phone,
});

/** The name that everybody else sees, said to be that. */
export function Alias({ alias }: { alias: string | null }) {
  const { t } = useI18n();
  if (alias === null) return null;
  return (
    <small className="alias">
      {' '}
      {`${t('users.alias')}: `}
      <bdi>{alias}</bdi>
    </small>
  );
}

export function Verified({ on }: { on: boolean }) {
  const { t } = useI18n();
  return on ? <span className="ok">{`✓ ${t('checks.verified')}`}</span> : null;
}

export function Photos({ images, alt, large }: { images: Image[]; alt: string; large?: boolean }) {
  if (images.length === 0) return null;
  return (
    <div className={large ? 'photos large' : 'photos'}>
      {images.map((image) => (
        <a key={image.id} href={image.w1280} target="_blank" rel="noreferrer">
          <img src={large ? image.w640 : image.w240} alt={alt} loading="lazy" />
        </a>
      ))}
    </div>
  );
}

/** Loading and failure look the same on every page. */
export function State({ query }: { query: { isPending: boolean; error: unknown; refetch: () => unknown } }) {
  const { t, error } = useI18n();
  if (query.error) {
    return (
      <div className="row" role="alert">
        <p className="note danger">{error(query.error)}</p>
        <button type="button" onClick={() => void query.refetch()}>
          {t('common.retry')}
        </button>
      </div>
    );
  }
  return query.isPending ? <p role="status">{t('common.loading')}</p> : null;
}

export interface Column<T> {
  head: string;
  cell: (row: T) => ReactNode;
  className?: string;
}
interface TableProps<T> {
  label: string;
  columns: Column<T>[];
  rows: readonly T[];
  rowKey: (row: T) => string | number;
  here?: (row: T) => boolean;
  empty?: string;
}
export function Table<T>({ label, columns, rows, rowKey, here, empty }: TableProps<T>) {
  const { t } = useI18n();
  if (rows.length === 0) return <p className="soft">{empty ?? t('common.empty')}</p>;
  return (
    <div className="scroll">
      <table aria-label={label}>
        <thead>
          <tr>
            {columns.map((column) => (
              <th key={column.head} scope="col">
                {column.head}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr
              key={rowKey(row)}
              className={here?.(row) ? 'here' : undefined}
              aria-current={here?.(row) || undefined}
            >
              {columns.map((column) => (
                <td key={column.head} className={column.className}>
                  {column.cell(row)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function More({
  query,
}: {
  query: Pick<UseInfiniteQueryResult, 'hasNextPage' | 'isFetchingNextPage' | 'fetchNextPage'>;
}) {
  const { t } = useI18n();
  if (!query.hasNextPage) return null;
  return (
    <div>
      <button type="button" disabled={query.isFetchingNextPage} onClick={() => void query.fetchNextPage()}>
        {t(query.isFetchingNextPage ? 'common.loading' : 'common.more')}
      </button>
    </div>
  );
}

export function Facts({ facts }: { facts: (false | readonly [label: string, value: ReactNode])[] }) {
  return (
    <dl className="facts">
      {facts.map(
        (fact) =>
          fact && (
            <FactLine key={fact[0]} label={fact[0]}>
              {fact[1]}
            </FactLine>
          ),
      )}
    </dl>
  );
}
const FactLine = ({ label, children }: { label: string; children: ReactNode }) => (
  <>
    <dt>{label}</dt>
    <dd>{children}</dd>
  </>
);
