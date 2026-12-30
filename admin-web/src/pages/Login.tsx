import { useMutation, useQuery } from '@tanstack/react-query';
import { signIn } from '../api/client';
import { api } from '../api/endpoints';
import { useI18n } from '../i18n';
import { LanguageSwitch } from '../ui/Shell';
import { Wordmark } from '../ui/Wordmark';

export function LoginPage({ onSignedIn }: { onSignedIn: () => void }) {
  const { t, error, language } = useI18n();
  const config = useQuery({ queryKey: ['config'], queryFn: api.config, staleTime: Infinity }).data;
  const login = useMutation({
    mutationFn: ({ identifier, password }: { identifier: string; password: string }) =>
      signIn(identifier, password),
    onSuccess: onSignedIn,
  });
  return (
    <main className="login">
      <div className="head">
        <h1>
          {config ? (
            <Wordmark name={language === 'ar' ? config.app.name_ar : config.app.name_en} />
          ) : (
            t('login.title')
          )}
        </h1>
        <span className="end">
          <LanguageSwitch />
        </span>
      </div>
      {config ? <p className="soft">{t('login.title')}</p> : null}
      <form
        onSubmit={(event) => {
          event.preventDefault();
          const values = new FormData(event.currentTarget);
          login.mutate({
            identifier: String(values.get('identifier')).trim(),
            password: String(values.get('password')),
          });
        }}
      >
        <label className="field">
          {t('login.identifier')}
          <input name="identifier" dir="ltr" autoComplete="username" required />
        </label>
        <label className="field">
          {t('login.password')}
          <input name="password" type="password" dir="ltr" autoComplete="current-password" required />
        </label>
        {login.error ? (
          <p role="alert" className="note danger">
            {error(login.error)}
          </p>
        ) : null}
        <button type="submit" className="main" disabled={login.isPending}>
          {t(login.isPending ? 'common.loading' : 'login.submit')}
        </button>
      </form>
    </main>
  );
}
