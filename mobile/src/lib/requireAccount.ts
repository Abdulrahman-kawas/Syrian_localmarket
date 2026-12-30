import { router, type Href } from 'expo-router';
import { useSession } from '@/state/session';

/** Runs the action, or opens sign-in first and comes back to `next`. */
export function requireAccount(next: Href, action: () => void): void {
  if (useSession.getState().stored) action();
  else router.push({ pathname: '/auth/sign-in', params: { next: String(next) } });
}

/** After signing in: back to where the account was needed, with the sign-in screens gone from the history. */
export function finishSignIn(next: string | undefined): void {
  router.dismissTo((next ?? '/me') as Href);
}
