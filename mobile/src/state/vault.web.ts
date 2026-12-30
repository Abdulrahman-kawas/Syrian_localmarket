import { kv } from './kv';

/** The web build is for development and tests; browsers have no keystore. */
export const vault = {
  get: kv.get,
  set: kv.set,
  remove: (key: string): void => {
    try {
      globalThis.localStorage?.removeItem(key);
    } catch {
      // Private windows can refuse storage.
    }
  },
};
