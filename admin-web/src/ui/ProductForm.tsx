import { useMutation } from '@tanstack/react-query';
import { useEffect, useRef, type ReactNode } from 'react';
import { ApiError } from '../api/client';
import { CATEGORIES, type Category, type Product, type ProductInput } from '../api/types';
import { useI18n } from '../i18n';

interface ProductFormProps {
  start: ProductInput;
  save: (product: ProductInput) => Promise<Product>;
  onSaved: (product: Product) => void;
  onCancel: () => void;
  children?: ReactNode;
}

/** Enter saves from any field, Escape leaves. The cursor starts in the first field that is still empty. */
export function ProductForm({ start, save, onSaved, onCancel, children }: ProductFormProps) {
  const { t, word, error } = useI18n();
  const form = useRef<HTMLFormElement>(null);
  const saving = useMutation({ mutationFn: save, onSuccess: onSaved });
  useEffect(() => {
    const fields = [...(form.current?.querySelectorAll('input') ?? [])];
    const first = fields.find((field) => field.value === '') ?? fields[0];
    first?.focus();
    first?.select();
  }, []);
  useEffect(() => {
    const leave = (event: KeyboardEvent) => {
      if (event.key === 'Escape') onCancel();
    };
    window.addEventListener('keydown', leave);
    return () => window.removeEventListener('keydown', leave);
  }, [onCancel]);
  const taken = saving.error instanceof ApiError && saving.error.details.field === 'name_ar';
  return (
    <form
      ref={form}
      className="filters product-form"
      onSubmit={(event) => {
        event.preventDefault();
        const values = new FormData(event.currentTarget);
        const text = (name: string) => String(values.get(name) ?? '').trim();
        saving.mutate({
          name_ar: text('name_ar'),
          name_en: text('name_en'),
          category: text('category') as Category,
          unit_label: text('unit_label') || null,
        });
      }}
    >
      <label className="field">
        {t('names.ar')}
        <input
          name="name_ar"
          dir="rtl"
          lang="ar"
          required
          minLength={2}
          maxLength={80}
          defaultValue={start.name_ar}
        />
      </label>
      <label className="field">
        {t('names.en')}
        <input
          name="name_en"
          dir="ltr"
          lang="en"
          required
          minLength={2}
          maxLength={80}
          defaultValue={start.name_en}
        />
      </label>
      <label className="field">
        {t('col.category')}
        <select name="category" defaultValue={start.category}>
          {CATEGORIES.map((value) => (
            <option key={value} value={value}>
              {word('category', value)}
            </option>
          ))}
        </select>
      </label>
      <label className="field">
        {t('names.unit')}
        <input
          name="unit_label"
          maxLength={30}
          defaultValue={start.unit_label ?? ''}
          placeholder={t('names.unitHint')}
        />
      </label>
      <button type="submit" className="main" disabled={saving.isPending}>
        {t(saving.isPending ? 'common.loading' : 'common.save')}
      </button>
      {children}
      <button type="button" onClick={onCancel}>
        {t('common.cancel')}
      </button>
      {saving.error ? (
        <p role="alert" className="note danger">
          {taken ? t('names.exists') : error(saving.error)}
        </p>
      ) : null}
    </form>
  );
}
