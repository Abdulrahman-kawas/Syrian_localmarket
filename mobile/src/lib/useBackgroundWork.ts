import { onlineManager } from '@tanstack/react-query';
import { useEffect } from 'react';
import { AppState } from 'react-native';
import { api } from '@/api/endpoints';
import { putClaim, putMe } from '@/api/queries';
import { useOutbox } from '@/state/outbox';
import { locateQuietly } from '@/state/position';
import { usePreferences } from '@/state/preferences';
import { useSession, useUser } from '@/state/session';

const RETRY_MS = 20_000;

async function sendSavedHandovers() {
  const { queue, flush } = useOutbox.getState();
  if (queue.length === 0 || !useSession.getState().stored) return;
  const answers = await flush().catch(() => []);
  answers.forEach((answer) => answer.claim && putClaim(answer.claim));
}

/** Things that must happen whichever screen is open: saved handovers go out, and the feed knows where we are. */
export function useBackgroundWork(): void {
  const waiting = useOutbox((s) => s.queue.length > 0);

  useEffect(() => {
    void locateQuietly();
  }, []);

  // Codes and notices sent outside the app follow the language chosen in it.
  const language = usePreferences((s) => s.language);
  const known = useUser()?.locale;
  useEffect(() => {
    if (!known || known === language) return;
    api.updateMe({ locale: language }).then(putMe, () => {});
  }, [known, language]);

  useEffect(() => {
    if (!waiting) return;
    const send = () => void sendSavedHandovers();
    send();
    const timer = setInterval(send, RETRY_MS);
    const appState = AppState.addEventListener('change', (state) => state === 'active' && send());
    const stopListening = onlineManager.subscribe((online) => online && send());
    return () => {
      clearInterval(timer);
      appState.remove();
      stopListening();
    };
  }, [waiting]);
}
