import { useEffect, useEffectEvent, useState } from 'react';
import { isOffline } from '@/api/client';
import { api } from '@/api/endpoints';
import type { Tiles, Uuid } from '@/api/types';
import { serverNow } from './clock';

export interface TilesView {
  state: Tiles['state'] | 'asking' | 'offline';
  tiles: string[] | null;
}

/** Asks for the nine numbers until they are ready, and for new ones when their time is over. */
export function useTiles(claimId: Uuid, round: number, onOffline?: () => void): TilesView {
  const [view, setView] = useState<TilesView>({ state: 'asking', tiles: null });
  const tellOffline = useEffectEvent(() => onOffline?.());
  useEffect(() => {
    let stopped = false;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const ask = async () => {
      let wait = 2000;
      try {
        const answer = await api.tiles(claimId);
        if (stopped) return;
        setView({ state: answer.state, tiles: answer.tiles });
        if (answer.state === 'disabled') return;
        wait = answer.poll_after_s * 1000;
        if (answer.state === 'ready' && answer.expires_at) {
          wait = Math.max(1000, Date.parse(answer.expires_at) - serverNow().getTime());
        }
      } catch (error) {
        if (stopped) return;
        if (isOffline(error)) {
          setView({ state: 'offline', tiles: null });
          tellOffline();
        }
      }
      timer = setTimeout(() => void ask(), wait);
    };
    void ask();
    return () => {
      stopped = true;
      clearTimeout(timer);
    };
  }, [claimId, round]);
  return view;
}
