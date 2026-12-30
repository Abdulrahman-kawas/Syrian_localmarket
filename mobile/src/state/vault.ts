import * as SecureStore from 'expo-secure-store';

/** The phone's keystore, for tokens and handover keys. Synchronous, so a cold start knows who is signed in. */
export const vault = {
  get: (key: string): string | null => {
    try {
      return SecureStore.getItem(key);
    } catch {
      // A restored backup cannot open the old phone's keystore: treat it as signed out.
      return null;
    }
  },
  set: (key: string, value: string): void => {
    try {
      SecureStore.setItem(key, value);
    } catch {
      // Signed in for this run only.
    }
  },
  remove: (key: string): void => {
    void SecureStore.deleteItemAsync(key).catch(() => {});
  },
};
