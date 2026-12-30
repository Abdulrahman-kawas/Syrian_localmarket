import { useMutation } from '@tanstack/react-query';
import { useState } from 'react';
import { queryClient } from '@/api/cache';
import { ApiError } from '@/api/client';
import { api, type Names } from '@/api/endpoints';
import type { CodeSent, Tokens } from '@/api/types';
import { useI18n } from '@/i18n';
import { toLatinDigits } from '@/i18n/format';
import { loadPendingCode, savePendingCode } from '@/state/pendingCode';
import { useSession } from '@/state/session';
import { finishSignIn } from './requireAccount';

type Step = 'address' | 'code' | 'names';
/** What proves who this is. The names go with it when the server asks for them. */
type Proof = { way: 'google'; credential: string } | { way: 'email'; code: string };

const is = (error: unknown, ...codes: string[]): error is ApiError =>
  error instanceof ApiError && codes.includes(error.code);
const text = (value: unknown): string => (typeof value === 'string' ? value : '');

/** The way in: an address and its code, or Google; and the names, the first time only. */
export function useSignIn(next: string | undefined) {
  const { language } = useI18n();
  const signIn = useSession((s) => s.signIn);
  const [sent, setSent] = useState(loadPendingCode);
  const [step, setStep] = useState<Step>(sent ? 'code' : 'address');
  const [email, setEmail] = useState(sent?.email ?? '');
  const [code, setCode] = useState('');
  const [names, setNames] = useState<Names>({ first_name: '', last_name: '' });
  // Google knows this person, but only a code can prove the address: the two are tied together with the code.
  const [toTie, setToTie] = useState<string>();
  const [proof, setProof] = useState<Proof | null>(null);

  const enter = useMutation({
    mutationFn: ({ by, called }: { by: Proof; called?: Names }): Promise<Tokens> =>
      by.way === 'google'
        ? api.google(by.credential, language, called)
        : api.emailVerify(
            { email: sent?.email ?? email.trim(), code: by.code, locale: language, credential: toTie },
            called,
          ),
    onSuccess: (tokens) => {
      savePendingCode(null);
      signIn(tokens);
      // Pages that refused a visitor start afresh.
      void queryClient.resetQueries({ predicate: ({ state }) => state.status === 'error' });
      finishSignIn(next);
    },
    onError: (error, { by }) => {
      if (is(error, 'NAME_NEEDED')) {
        // Typed names stay; otherwise what Google knows is a start.
        setNames((old) => ({
          first_name: old.first_name || text(error.details.first_name),
          last_name: old.last_name || text(error.details.last_name),
        }));
        setProof(by);
        setStep('names');
      } else if (by.way === 'email') {
        setCode('');
        // Also from the names, when they took longer than the code lives.
        if (is(error, 'WRONG_CODE', 'CODE_EXPIRED')) setStep('code');
      } else if (is(error, 'GOOGLE_REFUSED', 'GOOGLE_UNREACHABLE')) {
        if (error.details.reason === 'use_email') {
          setEmail(text(error.details.email));
          setToTie(by.credential);
        }
        setStep('address');
      }
    },
  });

  const send = useMutation({
    mutationFn: () => api.emailStart(toLatinDigits(email.trim()), language),
    onSuccess: (answer: CodeSent) => {
      const now = Date.now();
      const pending = {
        email: toLatinDigits(email.trim()),
        until: now + answer.expires_in * 1000,
        againAt: now + answer.resend_after * 1000,
        devCode: answer.dev_code,
      };
      savePendingCode(pending);
      setSent(pending);
      setCode('');
      enter.reset();
      setStep('code');
    },
  });

  const called = names.first_name.trim() && names.last_name.trim() ? trimmed(names) : undefined;
  const start = (by: Proof) => {
    send.reset();
    enter.mutate({ by, called });
  };

  return {
    step,
    email,
    setEmail,
    /** The code in flight: where it went and when another may be asked for. */
    sent,
    code,
    setCode,
    names,
    setNames,
    busy: enter.isPending,
    sending: send.isPending,
    // Being asked for the names is the next step, not a fault.
    error: is(enter.error, 'NAME_NEEDED') ? null : (enter.error ?? send.error),
    sendCode: () => {
      enter.reset();
      // Back and forth with the same address: its code is in the mail already, and the server gives no second yet.
      if (sent && sent.email === toLatinDigits(email.trim()) && Date.now() < sent.againAt) {
        savePendingCode(sent);
        setStep('code');
      } else send.mutate();
    },
    enterCode: (typed: string) => {
      setCode(typed);
      start({ way: 'email', code: typed });
    },
    enterGoogle: (credential: string) => start({ way: 'google', credential }),
    enterNames: () => proof && start(proof),
    /** One step back. False at the first one: the screen itself closes then. */
    back: (): boolean => {
      if (step === 'address') return false;
      enter.reset();
      send.reset();
      setCode('');
      // Another address: whoever comes back later starts with it, not with the old code.
      if (step === 'code') savePendingCode(null);
      setStep(step === 'names' && proof?.way === 'email' ? 'code' : 'address');
      return true;
    },
  };
}

const trimmed = ({ first_name, last_name }: Names): Names => ({
  first_name: first_name.trim(),
  last_name: last_name.trim(),
});
