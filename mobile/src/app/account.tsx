import { useMutation } from '@tanstack/react-query';
import { router } from 'expo-router';
import { useState } from 'react';
import { queryClient } from '@/api/cache';
import { api } from '@/api/endpoints';
import { putMe, useMe } from '@/api/queries';
import { Banner } from '@/components/Banner';
import { Button } from '@/components/Button';
import { CodeField } from '@/components/CodeField';
import { DevCode } from '@/components/DevCode';
import { ErrorNote } from '@/components/ErrorNote';
import { Facts } from '@/components/Facts';
import { Field } from '@/components/Field';
import { Screen } from '@/components/Screen';
import { Ask } from '@/components/Sheet';
import { SignInFirst } from '@/components/SignInFirst';
import { Txt } from '@/components/Txt';
import { useI18n } from '@/i18n';
import { damascusDay } from '@/i18n/format';
import { breakable, isolate, localPhone, syrianPhone } from '@/lib/validate';
import { useSession, useUser } from '@/state/session';
import type { Me } from '@/api/types';

export default function AccountScreen() {
  const { t } = useI18n();
  const stored = useUser();
  const me = useMe().data ?? stored;
  if (stored && me) return <Account me={me} />;
  return (
    <Screen flush title={t('me.account')}>
      <SignInFirst title="me.account" body="me.signedOut" next="/account" />
    </Screen>
  );
}

function Account({ me }: { me: Me }) {
  const { t, date } = useI18n();
  const [first, setFirst] = useState(me.first_name);
  const [last, setLast] = useState(me.last_name);
  const [alias, setAlias] = useState(me.alias ?? '');
  const [checked, setChecked] = useState(false);
  const [leaving, setLeaving] = useState(false);
  const [phone, setPhone] = useState(me.phone ? localPhone(me.phone) : '');
  const newPhone = phone.trim() ? syrianPhone(phone) : null;
  const phoneWrong = phone.trim() !== '' && newPhone === null;
  const newAlias = alias.trim() || null;
  const locked = me.alias_change_from !== null;
  const save = useMutation({
    mutationFn: () =>
      api.updateMe({
        first_name: first.trim(),
        last_name: last.trim(),
        ...(newAlias === me.alias ? {} : { alias: newAlias }),
        ...(newPhone === me.phone ? {} : { phone: newPhone }),
      }),
    onSuccess: (saved) => {
      putMe(saved);
      setAlias(saved.alias ?? '');
      setPhone(saved.phone ? localPhone(saved.phone) : '');
      // Offers from this home carry the name.
      void queryClient.invalidateQueries({ queryKey: ['mine'] });
    },
  });
  const changed =
    first.trim() !== me.first_name ||
    last.trim() !== me.last_name ||
    newAlias !== me.alias ||
    phoneWrong ||
    newPhone !== me.phone;
  const missing = (value: string) => (checked && !value.trim() ? t('invalid.name') : undefined);
  return (
    <Screen title={t('me.account')}>
      <Field
        label={t('auth.firstName')}
        hint={t(me.alias ? 'me.realNameHint' : 'auth.firstNameHint')}
        value={first}
        onChangeText={setFirst}
        error={missing(first)}
        maxLength={40}
      />
      <Field
        label={t('auth.lastName')}
        value={last}
        onChangeText={setLast}
        error={missing(last)}
        maxLength={40}
      />
      <Field
        label={t('common.optional', { label: t('me.alias') })}
        hint={
          me.alias_change_from
            ? t('me.aliasFrom', { date: date(damascusDay(new Date(me.alias_change_from))) })
            : `${t('me.aliasHint')} ${t('me.aliasOnce')}`
        }
        value={alias}
        onChangeText={setAlias}
        error={checked && newAlias !== null && newAlias.length < 2 ? t('invalid.alias') : undefined}
        editable={!locked}
        maxLength={30}
      />
      {locked && alias ? (
        <Button kind="quiet" label={t('me.aliasRemove')} onPress={() => setAlias('')} />
      ) : null}
      <Field
        label={t('common.optional', { label: t('auth.phone') })}
        placeholder={t('auth.phoneHint')}
        hint={t('me.phoneHint')}
        value={phone}
        onChangeText={setPhone}
        error={checked && phoneWrong ? t('invalid.phone') : undefined}
        inputMode="tel"
        autoComplete="tel"
      />
      {me.email ? <Facts facts={[{ label: t('auth.email'), value: breakable(me.email) }]} /> : null}
      <ErrorNote error={save.error} />
      {save.isSuccess && !changed ? <Banner kind="ok" text={t('shop.saved')} /> : null}
      <Button
        label={t('action.save')}
        disabled={!changed}
        busy={save.isPending}
        onPress={() => {
          setChecked(true);
          if (first.trim() && last.trim() && newAlias?.length !== 1 && !phoneWrong) save.mutate();
        }}
      />
      {me.verified ? (
        <Banner kind="ok" text={t('verify.person.verified')} />
      ) : (
        <Button
          kind="secondary"
          icon="shield"
          label={t('verify.person.title')}
          onPress={() => router.push('/verify')}
        />
      )}
      <Button kind="danger" label={t('me.delete')} onPress={() => setLeaving(true)} />
      <Leave me={me} open={leaving} onClose={() => setLeaving(false)} />
    </Screen>
  );
}

const CODE_LENGTH = 6;

/** Leaving for good is asked twice: here, and by a code to the address. Old accounts without one have a password. */
function Leave({ me, open, onClose }: { me: Me; open: boolean; onClose: () => void }) {
  const { t, language } = useI18n();
  const signOut = useSession((s) => s.signOut);
  const [code, setCode] = useState('');
  const [password, setPassword] = useState('');
  const { email } = me;
  const send = useMutation({ mutationFn: (to: string) => api.emailStart(to, language) });
  const remove = useMutation({
    mutationFn: () => api.deleteMe(email ? { code } : { password }),
    onSuccess: async () => {
      onClose();
      await signOut();
      router.dismissTo('/me');
    },
    onError: () => setCode(''),
  });
  return (
    <Ask
      danger
      open={open}
      title={t('me.delete')}
      body={t('me.delete.ask')}
      yes={t('me.delete')}
      busy={remove.isPending}
      disabled={email ? code.length < CODE_LENGTH : password.length < 8}
      onYes={() => remove.mutate()}
      onClose={onClose}
    >
      {!email ? (
        <Field
          secureTextEntry
          label={t('auth.password')}
          value={password}
          onChangeText={setPassword}
          autoCapitalize="none"
          autoComplete="current-password"
        />
      ) : send.data ? (
        <>
          {send.data.dev_code ? (
            <DevCode code={send.data.dev_code} onFill={setCode} />
          ) : (
            <Txt>{t('auth.codeSent', { email: isolate(email) })}</Txt>
          )}
          <CodeField
            label={t('auth.code')}
            value={code}
            length={CODE_LENGTH}
            onChange={setCode}
            disabled={remove.isPending}
          />
        </>
      ) : (
        <>
          <Txt>{t('me.delete.code')}</Txt>
          <Button
            kind="secondary"
            label={t('auth.sendCode')}
            busy={send.isPending}
            onPress={() => send.mutate(email)}
          />
        </>
      )}
      <ErrorNote error={remove.error ?? send.error} />
    </Ask>
  );
}
