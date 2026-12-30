import Storage from 'expo-sqlite/kv-store';

/** Small synchronous store, so language and theme are right on the very first frame. */
export const kv = {
  get: (key: string): string | null => {
    try {
      return Storage.getItemSync(key);
    } catch {
      return null;
    }
  },
  set: (key: string, value: string): void => {
    try {
      Storage.setItemSync(key, value);
    } catch {
      // A full disk must not stop the app; the choice just will not survive a restart.
    }
  },
};
