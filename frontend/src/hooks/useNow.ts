import { useEffect, useState } from 'react';

/**
 * The current time, redrawn every `intervalMs` while `active`.
 *
 * The backend long-poll keeps the data itself current; this clock exists only
 * so a countdown or an age moves between those updates. While inactive it
 * holds still, so a parked carrier costs no timer at all.
 */
export function useNow(intervalMs: number, active = true): Date {
  const [now, setNow] = useState(() => new Date());

  useEffect(() => {
    if (!active) {
      return;
    }
    const id = window.setInterval(() => setNow(new Date()), intervalMs);
    return () => window.clearInterval(id);
  }, [intervalMs, active]);

  return now;
}
