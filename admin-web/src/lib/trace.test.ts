import { describe, expect, it } from 'vitest';
import { event, homeTrace, LAYLA, SAMIA } from '../test/fixtures';
import { householdOf, traceCsv, traceOf } from './trace';

describe('traceOf', () => {
  it('reads who, how and the wrong tries of one reservation from the chain', () => {
    const claim = traceOf(homeTrace(), 'c-1');
    expect(claim?.taker.person).toEqual(SAMIA);
    expect(claim?.done).toMatchObject({ event: 'handed_over', method: 'live_type', giver: LAYLA });
    expect(claim?.failed).toEqual({ count: 1, methods: ['live_tap'] });
    expect(claim?.answer).toBeNull();
    expect(claim?.events.every((line) => line.claim_id === 'c-1')).toBe(true);
  });
  it('has no handover for a reservation nobody came for', () => {
    expect(traceOf(homeTrace(), 'c-0')?.done).toBeNull();
    expect(traceOf(homeTrace(), 'c-9')).toBeNull();
  });
  it('takes the last answer of the other side', () => {
    const trace = homeTrace();
    trace.events.push(event('disputed', { claim_id: 'c-1' }), event('confirmed', { claim_id: 'c-1' }));
    expect(traceOf(trace, 'c-1')?.answer).toBe('confirmed');
  });
});

describe('householdOf', () => {
  it('is the person who posted, for a home only', () => {
    expect(householdOf(homeTrace())).toEqual(LAYLA);
    const shop = homeTrace();
    shop.listing.provider = { id: 'p-1', name: 'فرن', kind: 'bakery' };
    expect(householdOf(shop)).toBeNull();
  });
});

describe('traceCsv', () => {
  const cells = (name: string) =>
    traceCsv([event('published', { actor: { user_id: null, name, alias: null, phone: '+963900000001' } })]);
  it('starts with a byte order mark and one line per event', () => {
    const csv = traceCsv(homeTrace().events);
    expect(csv.startsWith('\uFEFFseq,occurred_at')).toBe(true);
    expect(csv.trimEnd().split('\r\n')).toHaveLength(8);
  });
  it.each(['=1+1', '+1', '-1', '@SUM(A1)', '\tx'])('never lets a name run as a formula: %j', (name) => {
    expect(cells(name)).toContain(`'${name}`);
  });
  it('keeps the plus of phone numbers as text too', () => {
    expect(cells('ليلى')).toContain("'+963900000001");
  });
  it('quotes commas, quotes and line breaks', () => {
    expect(cells('a "b", c\nd')).toContain('"a ""b"", c\nd"');
  });
});
