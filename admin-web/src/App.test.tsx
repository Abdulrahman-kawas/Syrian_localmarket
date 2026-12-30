import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it } from 'vitest';
import { hasSession } from './api/client';
import { en } from './i18n/en';
import { BAKERY, homeTrace, OVERVIEW, provider, YOUSSEF } from './test/fixtures';
import { apiError, CONFIG, open, serve, tokens } from './test/server';

const button = (name: string) => screen.getByRole('button', { name });
/** The box a text stands in: one side of the handover, or one row of a table. */
const around = (element: HTMLElement, selector: string) => {
  const box = element.closest<HTMLElement>(selector);
  if (!box) throw new Error(`"${element.textContent}" is not inside ${selector}`);
  return box;
};

describe('sign-in page', () => {
  const fill = async (password: string) => {
    await userEvent.type(screen.getByLabelText(en['login.identifier']), ' admin@example.com ');
    await userEvent.type(screen.getByLabelText(en['login.password']), password);
    await userEvent.click(button(en['login.submit']));
  };

  it('stays closed after a wrong password and opens after the right one', async () => {
    serve({
      'GET /config': CONFIG,
      'POST /auth/login': ({ body }) =>
        (body as { password: string }).password === 'right-password'
          ? { body: tokens() }
          : apiError(401, 'INVALID_CREDENTIALS'),
      'GET /admin/overview': { body: OVERVIEW },
    });
    open('/', { signedIn: false });
    await fill('wrong-password');
    expect(await screen.findByRole('alert')).toHaveProperty('textContent', en['error.INVALID_CREDENTIALS']);
    expect(screen.queryByRole('navigation')).toBeNull();
    await userEvent.clear(screen.getByLabelText(en['login.password']));
    await userEvent.clear(screen.getByLabelText(en['login.identifier']));
    await fill('right-password');
    expect(await screen.findByRole('navigation')).toBeTruthy();
    expect(await screen.findByText('189')).toBeTruthy();
  });

  it('comes back when the session ends, and after signing out', async () => {
    const server = serve({
      'GET /config': CONFIG,
      'GET /admin/overview': { body: OVERVIEW },
      'POST /auth/logout': { status: 204 },
    });
    open('/');
    await userEvent.click(await screen.findByRole('button', { name: en['nav.signOut'] }));
    expect(await screen.findByLabelText(en['login.password'])).toBeTruthy();
    expect(hasSession()).toBe(false);
    expect(server.to('POST', '/auth/logout')).toHaveLength(1);
  });
});

describe('handover record', () => {
  const show = (trace = homeTrace(), path = '/trace/claim/c-1') => {
    const server = serve({ 'GET /config': CONFIG, 'GET /admin/trace': { body: trace } });
    open(path);
    return server;
  };
  const fact = (label: string) => screen.getByText(label, { selector: 'dt' }).nextElementSibling?.textContent;

  it('says who gave, who received, how it was proved and how often it failed', async () => {
    const server = show();
    await screen.findByText(en['trace.from']);
    expect(server.to('GET', '/admin/trace')[0].query).toEqual({ claim_id: 'c-1' });
    const giver = around(screen.getByText(en['trace.from']), '.giver');
    const receiver = around(screen.getByText(en['trace.to']), '.receiver');
    expect(giver.textContent).toContain('ليلى حداد');
    expect(giver.textContent).toContain('+963900000001');
    expect(receiver.textContent).toContain('سامية خوري');
    expect(receiver.textContent).toContain('+963900000002');
    expect(fact(en['trace.when'])).toBe('30/12/2026, 14:20');
    expect(fact(en['trace.method'])).toBe(en['method.live_type']);
    expect(fact(en['trace.strength'])).toBe('2 of 3');
    expect(fact(en['trace.failed'])).toBe(`1 (${en['method.live_tap']})`);
  });

  it('lists everyone else who reserved from the same offer', async () => {
    show();
    const table = await screen.findByRole('table', {
      name: 'Everyone who took or reserved from this offer (2)',
    });
    const other = around(within(table).getByText('رامي ديب'), 'tr');
    expect(other.textContent).toContain(en['claimState.expired']);
    expect(within(other).getByRole('link', { name: 'DI-WXYZ-900' }).getAttribute('href')).toBe(
      '/trace/claim/c-0',
    );
  });

  it('names the member of staff who handed over for a shop', async () => {
    const trace = homeTrace();
    trace.listing.provider = BAKERY;
    trace.events.forEach((line) => {
      line.provider = BAKERY;
      line.giver = YOUSSEF;
    });
    show(trace);
    const giver = around(await screen.findByText(en['trace.from']), '.giver');
    expect(giver.textContent).toContain('فرن القلعة');
    expect(giver.textContent).toContain(`${en['trace.handedBy']}: يوسف ديب`);
  });

  it('is calm about an intact chain', async () => {
    show();
    await screen.findByText(en['trace.chain.ok']);
    expect(screen.queryByRole('alert')).toBeNull();
  });
  it('raises an alarm about a broken chain', async () => {
    show(homeTrace({ chain_valid: false }));
    expect(await screen.findByRole('alert')).toHaveProperty('textContent', en['trace.chain.broken']);
    expect(screen.queryByText(en['trace.chain.ok'])).toBeNull();
  });

  it('says so when the food was not handed over', async () => {
    show(homeTrace(), '/trace/claim/c-0');
    expect(await screen.findByText(en['trace.notYet'])).toBeTruthy();
    expect(screen.queryByText(en['trace.strength'])).toBeNull();
  });

  it('stops an offer only with a reason, and warns everyone who took', async () => {
    let status: 'sold_out' | 'frozen' = 'sold_out';
    const server = serve({
      'GET /config': CONFIG,
      'GET /admin/trace': () => ({ body: homeTrace({ status }) }),
      'POST /admin/listings/l-1/freeze': () => {
        status = 'frozen';
        return { body: {} };
      },
      'POST /admin/listings/l-1/notify-takers': { body: { notified: 1 } },
    });
    open('/trace/listing/l-1');
    await userEvent.click(await screen.findByRole('button', { name: en['act.freeze'] }));
    const dialog = screen.getByRole('dialog');
    const reason = within(dialog).getByLabelText(en['act.reason']);
    expect(reason.hasAttribute('required')).toBe(true);
    await userEvent.type(reason, 'بلاغ عن ريحة');
    await userEvent.click(within(dialog).getByRole('button', { name: en['act.freeze'] }));
    await screen.findByText(en['act.done']);
    expect(server.to('POST', '/admin/listings/l-1/freeze')[0].body).toEqual({ reason: 'بلاغ عن ريحة' });
    expect(await screen.findByRole('button', { name: en['act.unfreeze'] })).toBeTruthy();
    expect(screen.getByText(en['act.done'])).toBeTruthy();

    await userEvent.click(button(en['act.warn']));
    await userEvent.type(screen.getByLabelText(en['act.noteAr']), 'لا تاكل منه');
    await userEvent.click(within(screen.getByRole('dialog')).getByRole('button', { name: en['act.warn'] }));
    await screen.findByText('Sent to 1.');
    expect(server.to('POST', '/admin/listings/l-1/notify-takers')[0].body).toEqual({
      kind: 'food_warning',
      note_ar: 'لا تاكل منه',
    });
  });
});

describe('shops and homes', () => {
  it('suspends one with a reason and lifts it again', async () => {
    let status: 'active' | 'suspended' = 'active';
    const server = serve({
      'GET /config': CONFIG,
      'GET /admin/providers/p-bakery': () => ({ body: provider({ status }) }),
      'GET /admin/trace': { body: { items: [], next_cursor: null, has_more: false } },
      'POST /admin/providers/p-bakery/suspend': ({ body }) => {
        status = (body as { on: boolean }).on ? 'suspended' : 'active';
        return { status: 204 };
      },
    });
    open('/providers/p-bakery');
    await screen.findByRole('heading', { name: 'فرن القلعة' });
    for (const [label, on] of [
      [en['act.suspend'], true],
      [en['act.unsuspend'], false],
    ] as const) {
      await userEvent.click(await screen.findByRole('button', { name: label }));
      const dialog = screen.getByRole('dialog');
      await userEvent.type(within(dialog).getByLabelText(en['act.reason']), 'سبب واضح');
      await userEvent.click(within(dialog).getByRole('button', { name: label }));
      await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull());
      // The answer stays in sight although the button now says the opposite.
      expect(await screen.findByText(en['act.done'])).toBeTruthy();
      expect(server.to('POST', '/admin/providers/p-bakery/suspend').at(-1)?.body).toEqual({
        on,
        reason: 'سبب واضح',
      });
    }
    expect(await screen.findByRole('button', { name: en['act.suspend'] })).toBeTruthy();
  });

  it('keeps the dialog open with the reason when the API refuses', async () => {
    serve({
      'GET /config': CONFIG,
      'GET /admin/providers/p-bakery': { body: provider() },
      'GET /admin/trace': { body: { items: [], next_cursor: null, has_more: false } },
      'POST /admin/providers/p-bakery/suspend': apiError(409, 'INVALID_STATE'),
    });
    open('/providers/p-bakery');
    await userEvent.click(await screen.findByRole('button', { name: en['act.suspend'] }));
    const dialog = screen.getByRole('dialog');
    await userEvent.type(within(dialog).getByLabelText(en['act.reason']), 'سبب');
    await userEvent.click(within(dialog).getByRole('button', { name: en['act.suspend'] }));
    expect(await within(dialog).findByRole('alert')).toHaveProperty('textContent', en['error.INVALID_STATE']);
    expect((within(dialog).getByLabelText(en['act.reason']) as HTMLTextAreaElement).value).toBe('سبب');
  });
});

describe('stuck jobs', () => {
  it('sends a dead job on its way again', async () => {
    let dead = [
      { id: 7, kind: 'notify', run_at: '2026-12-30T10:00:00Z', attempts: 8, last_error: 'timeout' },
    ];
    const server = serve({
      'GET /config': CONFIG,
      'GET /admin/jobs': ({ query }) => ({ body: query.state === 'dead' ? dead : [] }),
      'POST /admin/jobs/7/retry': () => {
        dead = [];
        return { status: 204 };
      },
    });
    open('/jobs');
    await userEvent.click(await screen.findByRole('button', { name: en['jobs.retry'] }));
    await waitFor(() => expect(screen.queryByText('timeout')).toBeNull());
    expect(server.to('POST', '/admin/jobs/7/retry')).toHaveLength(1);
  });
});
