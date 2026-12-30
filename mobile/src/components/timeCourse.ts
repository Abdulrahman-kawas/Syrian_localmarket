export const STEPS = 8;
const URGENT_MS = 60 * 60 * 1000;

export interface CourseState {
  /** Steps still full. At least one until the very end, so "open" never looks closed. */
  left: number;
  total: number;
  urgent: boolean;
}

/** Time left as a countable number of steps. How a step looks is up to the look. */
export function courseState(start: Date, end: Date, now: Date, steps = STEPS): CourseState {
  const remaining = end.getTime() - now.getTime();
  if (remaining <= 0) return { left: 0, total: steps, urgent: false };
  const length = Math.max(1, end.getTime() - start.getTime());
  const left = Math.min(steps, Math.max(1, Math.ceil((remaining / length) * steps)));
  // The last hour, or the last quarter of something shorter: a one-hour hold is not urgent from its first minute.
  return { left, total: steps, urgent: remaining <= Math.min(URGENT_MS, length / 4) };
}
