import { useEffect, useState } from 'react';
import { serverNow } from './clock';

/** The server's time, refreshed as often as the screen needs it. */
export function useNow(everyMs = 30_000): Date {
  const [now, setNow] = useState(serverNow);
  useEffect(() => {
    const timer = setInterval(() => setNow(serverNow()), everyMs);
    return () => clearInterval(timer);
  }, [everyMs]);
  return now;
}
