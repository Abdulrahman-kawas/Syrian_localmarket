import { router } from 'expo-router';

/** Whatever a visitor presses beyond looking: the way in first, and then exactly that. */
export const signInFor = (next: string) => router.push({ pathname: '/auth/sign-in', params: { next } });
export const signInForOffer = (id: string) => signInFor(`/listing/${id}`);
