import { create } from 'zustand';
import { ApiError, setCredentials } from '@/api/client';
import { api } from '@/api/endpoints';
import type { Me, Tokens } from '@/api/types';
import { usePreferences } from './preferences';
import { vault } from './vault';

interface Stored {
  access: string;
  refresh: string;
  user: Me;
}
interface Session {
  stored: Stored | null;
  signIn: (tokens: Tokens) => void;
  setMe: (user: Me) => void;
  signOut: () => Promise<void>;
}

const KEY = 'session.v1';

function load(): Stored | null {
  try {
    const parsed = JSON.parse(vault.get(KEY) ?? 'null') as Partial<Stored> | null;
    return parsed?.access && parsed.refresh && parsed.user ? (parsed as Stored) : null;
  } catch {
    return null;
  }
}

const listeners = new Set<() => void>();
/** Runs when an account leaves this phone: cached appointments and codes must go with it. */
export const onSignOut = (listener: () => void) => {
  listeners.add(listener);
};

export const useSession = create<Session>((set, get) => {
  const store = (stored: Stored | null) => {
    if (stored) vault.set(KEY, JSON.stringify(stored));
    else vault.remove(KEY);
    set({ stored });
  };
  const forget = () => {
    if (!get().stored) return;
    store(null);
    listeners.forEach((listener) => listener());
  };

  // Tokens rotate, so ten calls that fail together must share one refresh.
  let pending: Promise<string | null> | null = null;
  const refresh = async (): Promise<string | null> => {
    const stored = get().stored;
    if (!stored) return null;
    try {
      const tokens = await api.refresh(stored.refresh);
      store({ access: tokens.access_token, refresh: tokens.refresh_token, user: tokens.user });
      return tokens.access_token;
    } catch (error) {
      if (error instanceof ApiError && (error.status === 401 || error.code === 'ACCOUNT_SUSPENDED')) {
        forget();
        return null;
      }
      // A weak network is not the end of a session.
      throw error;
    }
  };

  setCredentials({
    access: () => get().stored?.access ?? null,
    refresh: () => (pending ??= refresh().finally(() => (pending = null))),
    language: () => usePreferences.getState().language,
  });

  return {
    stored: load(),
    signIn: (tokens) =>
      store({ access: tokens.access_token, refresh: tokens.refresh_token, user: tokens.user }),
    setMe: (user) => {
      const stored = get().stored;
      if (stored) store({ ...stored, user });
    },
    signOut: async () => {
      const token = get().stored?.refresh;
      forget();
      if (token) await api.logout(token).catch(() => {});
    },
  };
});

export const useUser = (): Me | null => useSession((s) => s.stored?.user ?? null);
