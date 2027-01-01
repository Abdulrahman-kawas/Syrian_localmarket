import type { ReactNode } from 'react';
import { useSearchParams } from 'react-router';
import { CATEGORIES } from '../api/types';
import { GOVERNORATES } from '../governorates';
import { useI18n } from '../i18n';

/** Filters live in the address, so a filtered list can be bookmarked and "back" works. */
export function useFilter(name: string): [string, (value: string) => void] {
  const [params, setParams] = useSearchParams();
  const set = (value: string) =>
    setParams(
      (old) => {
        const next = new URLSearchParams(old);
        if (value) next.set(name, value);
        else next.delete(name);
        return next;
      },
      { replace: true },
    );
  return [params.get(name) ?? '', set];
}

interface SelectProps {
  name: string;
  label: string;
  options: readonly (readonly [value: string, label: string])[];
}
export function SelectFilter({ name, label, options }: SelectProps) {
  const { t } = useI18n();
  const [value, set] = useFilter(name);
  return (
    <label className="field">
      {label}
      <select value={value} onChange={(event) => set(event.target.value)}>
        <option value="">{t('common.all')}</option>
        {options.map(([option, text]) => (
          <option key={option} value={option}>
            {text}
          </option>
        ))}
      </select>
    </label>
  );
}

export function GovernorateFilter() {
  const { t, language } = useI18n();
  return (
    <SelectFilter
      name="governorate"
      label={t('col.governorate')}
      options={GOVERNORATES.map((item) => [item.code, item[language]] as const)}
    />
  );
}

export function CategoryFilter() {
  const { t, word } = useI18n();
  return (
    <SelectFilter
      name="category"
      label={t('col.category')}
      options={CATEGORIES.map((value) => [value, word('category', value)] as const)}
    />
  );
}

/** Sent with Enter or the button: one question to the server, not one for every letter. */
export function TextFilter({ hint, children }: { hint?: string; children?: ReactNode }) {
  const { t } = useI18n();
  const [q, setQ] = useFilter('q');
  return (
    <form
      className="filters"
      onSubmit={(event) => {
        event.preventDefault();
        setQ(String(new FormData(event.currentTarget).get('q') ?? '').trim());
      }}
    >
      <label className="field">
        {t('common.filter')}
        <input key={q} name="q" type="search" defaultValue={q} placeholder={hint ?? t('search.hint')} />
      </label>
      <button type="submit">{t('common.apply')}</button>
      {children}
    </form>
  );
}
