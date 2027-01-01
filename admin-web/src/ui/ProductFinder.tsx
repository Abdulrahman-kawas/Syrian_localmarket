import { useQuery } from '@tanstack/react-query';
import { useDeferredValue, useEffect, useId, useRef, useState } from 'react';
import { api } from '../api/endpoints';
import type { Product } from '../api/types';
import { useI18n } from '../i18n';

interface FinderProps {
  /** Offered before anything is typed. */
  first: readonly Product[];
  onPick: (product: Product) => void;
  onCancel: () => void;
}

/** Find a product by a few letters: arrows choose, Enter takes it, Escape leaves. */
export function ProductFinder({ first, onPick, onCancel }: FinderProps) {
  const { t, word, language } = useI18n();
  const [typed, setTyped] = useState('');
  const [at, setAt] = useState(0);
  const list = useId();
  const input = useRef<HTMLInputElement>(null);
  const q = useDeferredValue(typed.trim());
  const found = useQuery({
    queryKey: ['products', 'find', q],
    queryFn: () => api.products({ q, limit: 8 }),
    enabled: q !== '',
    placeholderData: (before) => before,
  });
  useEffect(() => input.current?.focus(), []);
  const options = q === '' ? first : (found.data ?? []);
  const chosen = options[Math.min(at, options.length - 1)];
  return (
    <div className="finder">
      <input
        ref={input}
        role="combobox"
        aria-label={t('names.find')}
        aria-expanded={options.length > 0}
        aria-controls={list}
        aria-activedescendant={chosen ? list + chosen.id : undefined}
        autoComplete="off"
        placeholder={t('names.find')}
        value={typed}
        onChange={(event) => {
          setTyped(event.target.value);
          setAt(0);
        }}
        onKeyDown={(event) => {
          if (event.key === 'Escape') onCancel();
          else if (event.key === 'Enter') {
            if (chosen) onPick(chosen);
          } else if (event.key === 'ArrowDown') setAt(Math.min(at + 1, options.length - 1));
          else if (event.key === 'ArrowUp') setAt(Math.max(at - 1, 0));
          else return;
          event.preventDefault();
        }}
      />
      <ul role="listbox" id={list} aria-label={t('names.find')}>
        {options.map((product) => (
          <li
            key={product.id}
            id={list + product.id}
            role="option"
            aria-selected={product === chosen}
            onPointerDown={(event) => {
              event.preventDefault();
              onPick(product);
            }}
          >
            <bdi>{language === 'ar' ? product.name_ar : product.name_en}</bdi>{' '}
            <span className="soft">{word('category', product.category)}</span>
          </li>
        ))}
      </ul>
      {q !== '' && found.isSuccess && !found.isPlaceholderData && options.length === 0 ? (
        <p className="soft">{t('names.notFound')}</p>
      ) : null}
    </div>
  );
}
