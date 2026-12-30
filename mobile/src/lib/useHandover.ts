import { useMutation } from '@tanstack/react-query';
import { router } from 'expo-router';
import { useState } from 'react';
import { ApiError, isOffline } from '@/api/client';
import { api } from '@/api/endpoints';
import { putClaim } from '@/api/queries';
import type { Claim, HandoverEvent } from '@/api/types';
import { useOutbox } from '@/state/outbox';
import { serverNow, toTs } from './clock';
import { newId } from './ids';

export type Proof = Pick<HandoverEvent, 'method' | 'qr' | 'number' | 'code'>;

/** Sends one proof, or keeps it on the phone when there is no network. */
export function useHandover(claim: Claim | undefined) {
  const [saved, setSaved] = useState<{ verified: boolean } | null>(null);
  // The one tap is spent for good, also after the message about it has been cleared.
  const [tapSpent, setTapSpent] = useState(false);
  const mutation = useMutation({
    mutationFn: async ({ proof, verified }: { proof: Proof; verified: boolean }) => {
      if (!claim) throw new Error('no claim');
      const event: HandoverEvent = { ...proof, client_event_id: newId(), occurred_at: toTs(serverNow()) };
      try {
        return await api.handover(claim.id, event);
      } catch (error) {
        // The answer may have been lost after the server had finished the handover: the outbox sends the same
        // event again, and the server recognises it by its id. A tap is never kept: its numbers are gone by then.
        if (!isOffline(error) || proof.method === 'live_tap') throw error;
        useOutbox.getState().add({ ...event, claim_id: claim.id, verified });
        setSaved({ verified });
        return null;
      }
    },
    onSuccess: (done) => {
      if (!done) return;
      putClaim(done);
      router.dismissTo({ pathname: '/claim/[id]', params: { id: done.id, just: '1' } });
    },
    onError: (error) => {
      if (!(error instanceof ApiError)) return;
      const wrongTap = error.code === 'WRONG_CODE' && error.details.method === 'live_tap';
      if (wrongTap || error.code === 'TAP_DISABLED') setTapSpent(true);
      if (error.code === 'ALREADY_COMPLETED' && claim) void api.getClaim(claim.id).then(putClaim, () => {});
    },
  });
  const send = (proof: Proof, verified = false) => mutation.mutate({ proof, verified });
  return { ...mutation, send, saved, tapSpent };
}
