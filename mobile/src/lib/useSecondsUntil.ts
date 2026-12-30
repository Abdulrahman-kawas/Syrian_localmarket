import { useEffect, useState } from 'react';

const left = (at: number) => Math.max(0, Math.ceil((at - Date.now()) / 1000));

/** Counts down to a moment on this phone's own clock, second by second. */
export function useSecondsUntil(at: number): number {
  const [seconds, setSeconds] = useState(() => left(at));
  useEffect(() => {
    const tick = () => setSeconds(left(at));
    const first = setTimeout(tick, 0);
    const timer = setInterval(tick, 1000);
    return () => {
      clearTimeout(first);
      clearInterval(timer);
    };
  }, [at]);
  return seconds;
}
