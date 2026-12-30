import type { CustodyEvent, Person, ProofMethod, Taker, Trace } from '../api/types';

export interface TracedClaim {
  taker: Taker;
  /** The line that says the food changed hands, if it did. */
  done: CustodyEvent | null;
  failed: { count: number; methods: ProofMethod[] };
  answer: 'confirmed' | 'disputed' | null;
  events: CustodyEvent[];
}

/** Everything the record knows about one reservation, read from the custody chain and not from a copy of it. */
export function traceOf(trace: Trace, claimId: string): TracedClaim | null {
  const taker = trace.takers.find((item) => item.claim_id === claimId);
  if (!taker) return null;
  const events = trace.events.filter((event) => event.claim_id === claimId);
  const named = (...names: string[]) => events.filter((event) => names.includes(event.event));
  const failed = named('proof_failed');
  const answers = named('confirmed', 'disputed');
  return {
    taker,
    done: named('handed_over', 'attested').at(-1) ?? null,
    failed: {
      count: failed.length,
      methods: [...new Set(failed.flatMap(({ method }) => (method ? [method] : [])))],
    },
    answer: (answers.at(-1)?.event as 'confirmed' | 'disputed' | undefined) ?? null,
    events,
  };
}

/** A home has no name of its own: it is the person who posted the food. A shop answers null. */
export function householdOf(trace: Trace): Person | null {
  if (trace.listing.provider.name) return null;
  return trace.events.find((event) => event.event === 'published')?.giver ?? null;
}

const COLUMNS = [
  'seq',
  'occurred_at',
  'recorded_at',
  'event',
  'record_no',
  'actor',
  'actor_phone',
  'giver',
  'giver_phone',
  'provider',
  'receiver',
  'receiver_phone',
  'quantity',
  'method',
  'strength',
  'by_delegate',
  'distance_m',
  'detail',
] as const;

/**
 * A spreadsheet runs any cell that starts with one of these as a formula, and names come from strangers.
 * A leading apostrophe makes it text.
 */
function cell(value: unknown): string {
  let text = value === null || value === undefined ? '' : String(value);
  if (/^[=+\-@\t\r]/.test(text)) text = `'${text}`;
  return /[",\n\r]/.test(text) ? `"${text.replaceAll('"', '""')}"` : text;
}

/** With a byte order mark: without it Excel shows Arabic as noise. */
export function traceCsv(events: readonly CustodyEvent[]): string {
  const rows = events.map((event) => {
    const flat: Record<(typeof COLUMNS)[number], unknown> = {
      seq: event.seq,
      occurred_at: event.occurred_at,
      recorded_at: event.recorded_at,
      event: event.event,
      record_no: event.record_no,
      actor: event.actor?.name,
      actor_phone: event.actor?.phone,
      giver: event.giver?.name,
      giver_phone: event.giver?.phone,
      provider: event.provider.name,
      receiver: event.receiver?.name,
      receiver_phone: event.receiver?.phone,
      quantity: event.quantity,
      method: event.method,
      strength: event.strength,
      by_delegate: event.by_delegate,
      distance_m: event.distance_m,
      detail: Object.keys(event.detail).length ? JSON.stringify(event.detail) : null,
    };
    return COLUMNS.map((name) => cell(flat[name])).join(',');
  });
  return `\uFEFF${[COLUMNS.join(','), ...rows].join('\r\n')}\r\n`;
}

export function download(name: string, type: string, content: string): void {
  const url = URL.createObjectURL(new Blob([content], { type }));
  const link = document.createElement('a');
  link.href = url;
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
