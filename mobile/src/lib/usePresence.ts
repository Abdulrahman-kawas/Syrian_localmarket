import { useIsFocused } from 'expo-router';
import { useEffect, useRef, useState } from 'react';
import { AppState } from 'react-native';
import { api } from '@/api/endpoints';
import type { ClaimState, Uuid } from '@/api/types';
import { serverUnix } from './clock';
import { shownNumber, type Shown, type Told } from './showNumber';

interface Presence extends Shown {
  secondsLeft: number;
  tapAllowed: boolean;
  claimState: ClaimState | null;
}

const DEFAULT_POLL_S = 4;

/**
 * Keeps the receiver's number and the giver's tiles in agreement (contract 8.3): tells the server which number
 * is on this screen, and shows the one it names.
 */
export function usePresence(claimId: Uuid): Presence {
  const focused = useIsFocused();
  const [told, setTold] = useState<Told | null>(null);
  const [state, setState] = useState<{ tapAllowed: boolean; claimState: ClaimState | null }>({
    tapAllowed: true,
    claimState: null,
  });
  const [now, setNow] = useState(serverUnix);
  const shown = shownNumber(told, now);
  // Nothing has been said yet, but that is not the same as having no network.
  const [silent, setSilent] = useState(false);
  const showing = useRef(shown.step);
  useEffect(() => {
    showing.current = shown.step;
  }, [shown.step]);

  useEffect(() => {
    const timer = setInterval(() => setNow(serverUnix()), 500);
    return () => clearInterval(timer);
  }, []);

  useEffect(() => {
    if (!focused) return;
    let stopped = false;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const ask = async () => {
      let wait = DEFAULT_POLL_S;
      if (AppState.currentState !== 'background') {
        try {
          const answer = await api.presence(claimId, showing.current);
          if (stopped) return;
          wait = answer.poll_after_s;
          setTold({
            showStep: answer.show_step,
            changesAt: Date.parse(answer.changes_at) / 1000,
            answeredAt: serverUnix(),
          });
          setState({ tapAllowed: answer.tap_allowed, claimState: answer.claim_state });
          setSilent(false);
        } catch {
          if (stopped) return;
          setSilent(true);
        }
      }
      timer = setTimeout(() => void ask(), wait * 1000);
    };
    void ask();
    return () => {
      stopped = true;
      clearTimeout(timer);
    };
  }, [claimId, focused]);

  return {
    ...shown,
    ...state,
    offline: shown.offline && silent,
    secondsLeft: Math.max(0, Math.round(shown.changesAt - now)),
  };
}
