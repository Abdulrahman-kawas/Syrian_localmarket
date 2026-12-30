/** The web build is for trying the app out; it receives no push. */
export const usePush = (): void => {};
export const usePushQuestion = (): (() => Promise<void>) | null => null;
