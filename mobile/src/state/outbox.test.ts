import { ApiError } from '@/api/client';
import { api } from '@/api/endpoints';
import type { HandoverEvent, SyncAnswer } from '@/api/types';
import { kv } from './kv';
import { useOutbox, type QueuedHandover } from './outbox';

const event = (n: number, over: Partial<QueuedHandover> = {}): QueuedHandover => ({
  client_event_id: `event-${n}`,
  claim_id: `claim-${n}`,
  method: 'live_type',
  number: '4821',
  occurred_at: '2026-05-10T14:40:00Z',
  verified: false,
  ...over,
});
type Sent = (HandoverEvent & { claim_id: string })[];
const answer = ({ client_event_id, claim_id }: Sent[number], over: Partial<SyncAnswer> = {}): SyncAnswer => ({
  client_event_id,
  claim_id,
  result: 'completed',
  code: null,
  claim: null,
  ...over,
});
const offline = new ApiError(0, 'OFFLINE', '');
const sync = jest.spyOn(api, 'sync');
const box = () => useOutbox.getState();

beforeEach(() => {
  sync.mockReset();
  box().clear();
});

describe('handovers saved without a network', () => {
  it('are on the phone’s disk at once, and only the last one per reservation', () => {
    box().add(event(1));
    box().add(event(2));
    box().add(event(1, { client_event_id: 'event-1b', number: '7733' }));
    expect(box().queue.map((item) => item.client_event_id)).toEqual(['event-2', 'event-1b']);
    expect(JSON.parse(kv.get('outbox.v1') ?? '')).toEqual(box().queue);
  });

  it('leave the phone once they are answered, and tell what became of them', async () => {
    box().add(event(1));
    box().add(event(2));
    sync.mockImplementation(async (events: Sent) =>
      events.map((item) => answer(item, item.claim_id === 'claim-2' ? { result: 'downgraded' } : {})),
    );
    const answers = await box().flush();
    expect(answers).toHaveLength(2);
    expect(box().queue).toEqual([]);
    expect(box().answers['claim-2'].result).toBe('downgraded');
    // What only this phone knows is not sent.
    expect(sync.mock.calls[0][0][0]).not.toHaveProperty('verified');
  });

  it('stay when there is still no network', async () => {
    box().add(event(1));
    sync.mockRejectedValue(offline);
    await expect(box().flush()).resolves.toEqual([]);
    expect(box().queue).toHaveLength(1);
  });

  it('stay when the server fails, and the failure is not hidden', async () => {
    box().add(event(1));
    sync.mockRejectedValue(new ApiError(500, 'INTERNAL_ERROR', ''));
    await expect(box().flush()).rejects.toMatchObject({ status: 500 });
    expect(box().queue).toHaveLength(1);
  });

  it('keep one that was added while the others were on their way', async () => {
    box().add(event(1));
    sync.mockImplementationOnce(async (events: Sent) => {
      box().add(event(2));
      return events.map((item) => answer(item));
    });
    sync.mockRejectedValueOnce(offline);
    await box().flush();
    expect(box().queue.map((item) => item.claim_id)).toEqual(['claim-2']);
  });

  it('are sent once when two causes ask at the same time', async () => {
    box().add(event(1));
    sync.mockImplementation(async (events: Sent) => events.map((item) => answer(item)));
    await Promise.all([box().flush(), box().flush()]);
    expect(sync).toHaveBeenCalledTimes(1);
  });

  it('go out fifty at a time', async () => {
    for (let n = 0; n < 60; n += 1) box().add(event(n));
    sync.mockImplementation(async (events: Sent) => events.map((item) => answer(item)));
    await box().flush();
    expect(sync.mock.calls.map(([events]) => events.length)).toEqual([50, 10]);
  });

  it('do not turn in circles when the server answers nothing', async () => {
    box().add(event(1));
    sync.mockResolvedValue([]);
    await box().flush();
    expect(sync).toHaveBeenCalledTimes(1);
    expect(box().queue).toHaveLength(1);
  });
});
