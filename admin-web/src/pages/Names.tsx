import { useQueryClient } from '@tanstack/react-query';
import { useEffect, useState, type KeyboardEvent } from 'react';
import { api } from '../api/endpoints';
import { NAME_STATES, type Category, type Product, type ProductName } from '../api/types';
import { useI18n } from '../i18n';
import { CategoryFilter, TextFilter, useFilter } from '../ui/Filters';
import { More, State } from '../ui/parts';
import { ProductFinder } from '../ui/ProductFinder';
import { ProductForm } from '../ui/ProductForm';
import { Tabs } from '../ui/Tabs';
import { usePages } from '../ui/usePages';

/** So many rows before the end the next ones are fetched, so that the arrow key never has to wait. */
const AHEAD = 12;
const rowId = (id: string) => `name-${id}`;
/** What the keys 1, 2 and 3 stand for. */
const choicesOf = (row: ProductName) => row.similar.filter((product) => product.id !== row.product?.id);

export function NamesPage() {
  const { t, word } = useI18n();
  const [state] = useFilter('state');
  return (
    <>
      <h1>{t('nav.names')}</h1>
      <Tabs
        name="state"
        label={t('nav.names')}
        options={[
          ...NAME_STATES.map((value) => [value, word('nameState', value)] as const),
          ['products', t('names.products')],
          ['stopped', t('names.stopped')],
        ]}
      />
      {state === 'products' || state === 'stopped' ? (
        <Products key={state} active={state === 'products'} />
      ) : (
        <Names key={state} state={state || 'new'} />
      )}
    </>
  );
}

/** What people typed, the most used first. Built for one hand on the keyboard: there will be thousands. */
function Names({ state }: { state: string }) {
  const { t, error } = useI18n();
  const queries = useQueryClient();
  const [q] = useFilter('q');
  const [category] = useFilter('category');
  const query = usePages('names', api.names, { state, q, category, limit: 50 });
  // Decided rows leave at once and the answer is not waited for; one that fails comes back.
  const [done, setDone] = useState<ReadonlySet<string>>(new Set());
  const [failed, setFailed] = useState('');
  const [active, setActive] = useState<string | null>(null);
  const [open, setOpen] = useState<'new' | 'find' | null>(null);
  const rows = query.rows.filter((row) => !done.has(row.id));
  const index = Math.max(
    0,
    rows.findIndex((row) => row.id === active),
  );

  const { hasNextPage, isFetchingNextPage, fetchNextPage } = query;
  useEffect(() => {
    if (hasNextPage && !isFetchingNextPage && rows.length - index < AHEAD) void fetchNextPage();
  }, [hasNextPage, isFetchingNextPage, fetchNextPage, rows.length, index]);

  const goTo = (row: ProductName | undefined) => {
    setOpen(null);
    setActive(row?.id ?? null);
    if (row) document.getElementById(rowId(row.id))?.focus();
  };
  const leave = (row: ProductName) => {
    goTo(rows[index + 1] ?? rows[index - 1]);
    setDone((before) => new Set(before).add(row.id));
    setFailed('');
  };
  const decide = (row: ProductName, act: () => Promise<unknown>) => {
    leave(row);
    act().catch((reason: unknown) => {
      setDone((before) => new Set([...before].filter((id) => id !== row.id)));
      setFailed(t('names.failed', { name: row.text, reason: error(reason) }));
    });
  };
  const link = (row: ProductName, product: Product) => decide(row, () => api.linkName(row.id, product.id));
  const ignore = (row: ProductName) => decide(row, () => api.ignoreName(row.id));

  /** By the place of the key, so that it works with an Arabic keyboard as well. */
  const onKey = (event: KeyboardEvent, row: ProductName) => {
    if (event.ctrlKey || event.metaKey || event.altKey) return;
    const similar = choicesOf(row)[Number(/^(?:Digit|Numpad)([1-3])$/.exec(event.code)?.[1]) - 1];
    if (event.code === 'ArrowDown') goTo(rows[index + 1] ?? row);
    else if (event.code === 'ArrowUp') goTo(rows[index - 1] ?? row);
    else if (event.code === 'KeyN') setOpen('new');
    else if (event.code === 'KeyL') setOpen('find');
    else if (event.code === 'KeyI' && state !== 'ignored') ignore(row);
    else if (similar) link(row, similar);
    else return;
    event.preventDefault();
  };

  return (
    <>
      <p className="soft keys">
        <Keys keys={['↓', '↑']} says={t('names.key.move')} />
        <Keys keys={['1', '2', '3']} says={t('names.key.similar')} />
        <Keys keys={['N']} says={t('names.key.new')} />
        <Keys keys={['L']} says={t('names.key.link')} />
        <Keys keys={['I']} says={t('names.key.ignore')} />
      </p>
      <TextFilter hint={t('names.find')}>
        <CategoryFilter />
      </TextFilter>
      {failed ? (
        <p role="alert" className="note danger">
          {failed}
        </p>
      ) : null}
      <State query={query} />
      {query.isSuccess && rows.length === 0 && !hasNextPage ? (
        <p className="soft">{t('names.none')}</p>
      ) : null}
      <ul className="names">
        {rows.map((row, place) => (
          <Row
            key={row.id}
            row={row}
            on={place === index}
            open={place === index ? open : null}
            onKey={(event) => onKey(event, row)}
            onOpen={(what) => {
              setActive(row.id);
              setOpen(what);
            }}
            onClose={() => goTo(row)}
            onLink={(product) => link(row, product)}
            onIgnore={state === 'ignored' ? undefined : () => ignore(row)}
            onAdded={() => {
              leave(row);
              // Names spelled like it went with it, and it may now be close to others.
              void queries.invalidateQueries({ queryKey: ['names'] });
            }}
          />
        ))}
      </ul>
      <More query={query} />
    </>
  );
}

interface RowProps {
  row: ProductName;
  on: boolean;
  open: 'new' | 'find' | null;
  onKey: (event: KeyboardEvent) => void;
  onOpen: (what: 'new' | 'find') => void;
  onClose: () => void;
  onLink: (product: Product) => void;
  onIgnore?: () => void;
  onAdded: () => void;
}
function Row({ row, on, open, onKey, onOpen, onClose, onLink, onIgnore, onAdded }: RowProps) {
  const { t, word, number, language } = useI18n();
  const nameOf = (product: Product) => (language === 'ar' ? product.name_ar : product.name_en);
  // Only the row in hand has stops for the Tab key: fifty rows of buttons would be a wall.
  const stop = on ? 0 : -1;
  const arabic = /[؀-ۿ]/.test(row.text);
  return (
    <li className={on ? 'on' : undefined}>
      <button
        type="button"
        id={rowId(row.id)}
        tabIndex={stop}
        className="name"
        aria-label={t('names.row', { name: row.text, uses: row.uses, givers: row.givers })}
        aria-keyshortcuts="ArrowDown ArrowUp 1 2 3 N L I"
        onKeyDown={onKey}
        onClick={() => onOpen('new')}
      >
        <bdi>{row.text}</bdi>
      </button>
      <div className="count">
        {t('names.uses', { uses: row.uses, givers: row.givers })}
        <div className="soft">{word('category', row.category)}</div>
      </div>
      <div className="row">
        {row.product ? <b>{`← ${nameOf(row.product)}`}</b> : null}
        {choicesOf(row).map((product, n) => (
          <button key={product.id} type="button" tabIndex={stop} onClick={() => onLink(product)}>
            <kbd>{number(n + 1)}</kbd> <bdi>{nameOf(product)}</bdi>
          </button>
        ))}
        <button type="button" className="link" tabIndex={stop} onClick={() => onOpen('new')}>
          {t('names.new')}
        </button>
        <button type="button" className="link" tabIndex={stop} onClick={() => onOpen('find')}>
          {t('names.link')}
        </button>
        {onIgnore ? (
          <button type="button" className="link" tabIndex={stop} onClick={onIgnore}>
            {t('names.ignore')}
          </button>
        ) : null}
      </div>
      {open === 'new' ? (
        <ProductForm
          start={{
            name_ar: arabic ? row.text : '',
            name_en: arabic ? '' : row.text,
            category: row.category,
            unit_label: null,
          }}
          save={(product) => api.addProduct(product, row.id)}
          onSaved={onAdded}
          onCancel={onClose}
        />
      ) : null}
      {open === 'find' ? <ProductFinder first={row.similar} onPick={onLink} onCancel={onClose} /> : null}
    </li>
  );
}

const Keys = ({ keys, says }: { keys: string[]; says: string }) => (
  <span>
    {keys.map((key) => (
      <kbd key={key}>{key}</kbd>
    ))}{' '}
    {says}
  </span>
);

/** The fixed list itself: what the posting form suggests, or what it no longer does. */
function Products({ active }: { active: boolean }) {
  const { t, word, language, error } = useI18n();
  const queries = useQueryClient();
  const [q] = useFilter('q');
  const [category] = useFilter('category');
  const [open, setOpen] = useState<string | null>(null);
  const [failed, setFailed] = useState('');
  const query = usePages('products', api.allProducts, { active: String(active), q, category, limit: 50 });
  const again = () => {
    setOpen(null);
    setFailed('');
    void queries.invalidateQueries({ queryKey: ['products'] });
  };
  const nameOf = (product: Product) => (language === 'ar' ? product.name_ar : product.name_en);
  const suggest = (product: Product, on: boolean) =>
    void api
      .changeProduct(product.id, { active: on })
      .then(again)
      .catch((reason: unknown) =>
        setFailed(t('names.failed', { name: nameOf(product), reason: error(reason) })),
      );
  const blank = { name_ar: '', name_en: '', category: (category || 'bread') as Category, unit_label: null };
  return (
    <>
      <TextFilter hint={t('names.find')}>
        <CategoryFilter />
      </TextFilter>
      {open === 'add' ? (
        <ProductForm start={blank} save={api.addProduct} onSaved={again} onCancel={() => setOpen(null)} />
      ) : active ? (
        <div>
          <button type="button" onClick={() => setOpen('add')}>
            {t('names.new')}
          </button>
        </div>
      ) : null}
      {failed ? (
        <p role="alert" className="note danger">
          {failed}
        </p>
      ) : null}
      <State query={query} />
      {query.isSuccess && query.rows.length === 0 ? <p className="soft">{t('names.noProducts')}</p> : null}
      <ul className="names">
        {query.rows.map((product) => (
          <li key={product.id}>
            <div>
              <b>
                <bdi>{nameOf(product)}</bdi>
              </b>
              <div className="soft">
                <bdi>{language === 'ar' ? product.name_en : product.name_ar}</bdi>
              </div>
            </div>
            <div>
              {word('category', product.category)}
              <div className="soft">{product.unit_label}</div>
            </div>
            <div className="row">
              {active ? (
                <button
                  type="button"
                  className="link"
                  aria-label={t('names.editOne', { name: nameOf(product) })}
                  onClick={() => setOpen(product.id)}
                >
                  {t('names.edit')}
                </button>
              ) : (
                <button
                  type="button"
                  aria-label={t('names.bringBackOne', { name: nameOf(product) })}
                  onClick={() => suggest(product, true)}
                >
                  {t('names.bringBack')}
                </button>
              )}
            </div>
            {open === product.id ? (
              <ProductForm
                start={product}
                save={(body) => api.changeProduct(product.id, body)}
                onSaved={again}
                onCancel={() => setOpen(null)}
              >
                <button type="button" className="stop" onClick={() => suggest(product, false)}>
                  {t('names.stop')}
                </button>
              </ProductForm>
            ) : null}
          </li>
        ))}
      </ul>
      <More query={query} />
    </>
  );
}
