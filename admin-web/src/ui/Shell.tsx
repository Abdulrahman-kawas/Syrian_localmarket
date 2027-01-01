import { useQuery } from '@tanstack/react-query';
import { useEffect, useRef, useState, type PropsWithChildren } from 'react';
import { NavLink, useLocation, useNavigate, useSearchParams } from 'react-router';
import { api } from '../api/endpoints';
import { useI18n, type StringKey } from '../i18n';
import { Wordmark } from './Wordmark';

const LINKS: readonly (readonly [to: string, label: StringKey])[] = [
  ['/', 'nav.overview'],
  ['/reports', 'nav.reports'],
  ['/checks', 'nav.checks'],
  ['/offers', 'nav.listings'],
  ['/invoices', 'nav.invoices'],
  ['/providers', 'nav.providers'],
  ['/carriers', 'nav.carriers'],
  ['/people', 'nav.users'],
  ['/names', 'nav.names'],
  ['/market', 'nav.market'],
  ['/jobs', 'nav.jobs'],
  ['/log', 'nav.audit'],
];

export function LanguageSwitch() {
  const { t, language, setLanguage } = useI18n();
  const other = language === 'ar' ? 'en' : 'ar';
  return (
    <button type="button" className="link" lang={other} onClick={() => setLanguage(other)}>
      {t('nav.language')}
    </button>
  );
}

export function Shell({ children, onSignOut }: PropsWithChildren<{ onSignOut: () => void }>) {
  const { t, language } = useI18n();
  const config = useQuery({ queryKey: ['config'], queryFn: api.config, staleTime: Infinity }).data;
  const name = config ? (language === 'ar' ? config.app.name_ar : config.app.name_en) : '';
  const title = t('app.title', { app: name }).trim();
  const main = useRef<HTMLElement>(null);
  const { pathname } = useLocation();
  useEffect(() => {
    document.title = title;
  }, [title]);
  // A screen reader hears the new page, and the next Tab starts inside it.
  useEffect(() => main.current?.focus({ preventScroll: true }), [pathname]);
  return (
    <div className="shell">
      <a className="skip" href="#content">
        {t('nav.skip')}
      </a>
      <header className="side">
        <div className="brand">
          <Wordmark name={title} />
        </div>
        <nav aria-label={t('nav.main')}>
          {LINKS.map(([to, label]) => (
            <NavLink key={to} to={to} end={to === '/'}>
              {t(label)}
            </NavLink>
          ))}
        </nav>
        <div className="foot">
          <LanguageSwitch />
          <button type="button" className="link" onClick={onSignOut}>
            {t('nav.signOut')}
          </button>
        </div>
      </header>
      <div className="top">
        <SearchBox />
      </div>
      <main id="content" ref={main} tabIndex={-1}>
        {children}
      </main>
    </div>
  );
}

function SearchBox() {
  const { t } = useI18n();
  const go = useNavigate();
  const [params] = useSearchParams();
  const { pathname } = useLocation();
  const asked = pathname === '/search' ? (params.get('q') ?? '') : '';
  const [text, setText] = useState(asked);
  return (
    <form
      role="search"
      className="search"
      onSubmit={(event) => {
        event.preventDefault();
        const q = text.trim();
        if (q.length >= 2) void go(`/search?q=${encodeURIComponent(q)}`);
      }}
    >
      <input
        type="search"
        aria-label={t('search.label')}
        placeholder={t('search.hint')}
        value={text}
        minLength={2}
        required
        onChange={(event) => setText(event.target.value)}
      />
      <button type="submit" className="main">
        {t('search.submit')}
      </button>
    </form>
  );
}
