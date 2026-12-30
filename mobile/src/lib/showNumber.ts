import { STEP_SECONDS } from './proof';

/** What the receiver's phone remembers of the last presence answer (contract 8.3). Times are server unix seconds. */
export interface Told {
  showStep: number;
  changesAt: number;
  answeredAt: number;
}
export interface Shown {
  step: number;
  /** When the number will change, as far as the phone knows. */
  changesAt: number;
  offline: boolean;
}

export const SILENCE_SECONDS = 30;
const endOf = (step: number) => (step + 1) * STEP_SECONDS;

/**
 * Which step's number is on screen.
 *
 * While answers arrive the number is always the one the server named: the giver may be looking at tiles made
 * for it, so the phone must not roll over by itself. After 30 seconds of silence the phone counts alone, but
 * still honours a number the server had pinned, until its time is up.
 */
export function shownNumber(told: Told | null, now: number): Shown {
  const current = Math.floor(now / STEP_SECONDS);
  if (!told) return { step: current, changesAt: endOf(current), offline: true };
  if (now - told.answeredAt <= SILENCE_SECONDS) {
    return { step: told.showStep, changesAt: told.changesAt, offline: false };
  }
  const pinned = told.changesAt !== endOf(told.showStep);
  if (pinned && now < told.changesAt) {
    return { step: told.showStep, changesAt: told.changesAt, offline: true };
  }
  // A pinned number may have been shown as tiles, which closes typing for it: move past it.
  const step = Math.max(current, pinned ? told.showStep + 1 : told.showStep);
  return { step, changesAt: endOf(step), offline: true };
}
