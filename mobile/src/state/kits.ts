import type { Claim, ProofKit, Uuid } from '@/api/types';
import { kv } from './kv';
import { vault } from './vault';

/**
 * What a receiver needs to prove a pickup without a network: the key of the live number, the signed square and
 * the backup number. Kept in the phone's keystore, never in the ordinary cache, and only while the claim is open.
 */
const INDEX = 'kits.v1';
const name = (id: Uuid) => `kit.${id}`;

const ids = (): Uuid[] => (kv.get(INDEX) ?? '').split(',').filter(Boolean);

function forget(id: Uuid) {
  const known = ids();
  if (!known.includes(id)) return;
  vault.remove(name(id));
  kv.set(INDEX, known.filter((other) => other !== id).join(','));
}

/** Call with every claim that arrives. */
export function rememberKit(claim: Claim): void {
  if (!claim.proof_kit) {
    if (claim.state !== 'reserved') forget(claim.id);
    return;
  }
  const known = ids();
  if (known.includes(claim.id)) return;
  vault.set(name(claim.id), JSON.stringify(claim.proof_kit));
  kv.set(INDEX, [...known, claim.id].join(','));
}

export function savedKit(id: Uuid): ProofKit | null {
  try {
    return JSON.parse(vault.get(name(id)) ?? 'null') as ProofKit | null;
  } catch {
    return null;
  }
}

export const forgetKits = (): void => ids().forEach(forget);
