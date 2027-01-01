import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import type { Insights } from '../api/types';
import { en } from '../i18n/en';
import { check, homeTrace, LAYLA, OVERVIEW, product, provider, typedName, user } from '../test/fixtures';
import { apiError, CONFIG, open, serve, type Asked } from '../test/server';

const page = <T,>(items: T[], next_cursor: string | null = null) => ({
  body: { items, next_cursor, has_more: next_cursor !== null },
});
const button = (name: string | RegExp) => screen.getByRole('button', { name });

describe('verification requests', () => {
  it('shows the picture and the asker, approves at once and says so', async () => {
    let waiting = [check()];
    const server = serve({
      'GET /config': CONFIG,
      'GET /admin/verifications': () => page(waiting),
      'POST /admin/verifications/v-1/decide': () => {
        waiting = [];
        return { body: check({ state: 'verified' }) };
      },
    });
    open('/checks');
    const card = await screen.findByRole('region', { name: 'فرن القلعة' });
    expect(within(card).getByRole('img').getAttribute('src')).toBe('/a640.webp');
    expect(within(card).getByRole('link', { name: 'ليلى حداد' }).getAttribute('href')).toBe(
      '/people/u-layla',
    );
    expect(card.textContent).toContain('أم محمد');
    await userEvent.click(button(en['checks.approve']));
    await waitFor(() => expect(screen.queryByRole('region', { name: 'فرن القلعة' })).toBeNull());
    expect(screen.getByRole('status').textContent).toBe('فرن القلعة is verified.');
    expect(server.to('POST', '/admin/verifications/v-1/decide')[0]?.body).toEqual({ approve: true });
    expect(server.to('GET', '/admin/verifications')[0]?.query.state).toBe('pending');
  });
  it('refuses only with a reason, and sends it', async () => {
    const server = serve({
      'GET /config': CONFIG,
      'GET /admin/verifications': page([check()]),
      'POST /admin/verifications/v-1/decide': { body: check({ state: 'rejected' }) },
    });
    open('/checks');
    await userEvent.click(await screen.findByRole('button', { name: en['checks.refuse'] }));
    const dialog = screen.getByRole('dialog');
    await userEvent.click(within(dialog).getByRole('button', { name: en['checks.refuse'] }));
    expect(server.to('POST', '/admin/verifications/v-1/decide')).toHaveLength(0);
    await userEvent.type(within(dialog).getByLabelText(en['act.reason']), 'No sign in the picture');
    await userEvent.click(within(dialog).getByRole('button', { name: en['checks.refuse'] }));
    await waitFor(() =>
      expect(server.to('POST', '/admin/verifications/v-1/decide')[0]?.body).toEqual({
        approve: false,
        reason: 'No sign in the picture',
      }),
    );
  });
  it('shows where a checked shop moved to, and agrees to the new place', async () => {
    let waiting = [
      check({
        move: {
          from: { lat: 33.5138, lng: 36.2985 },
          to: { lat: 33.51515, lng: 36.2985 },
          distance_m: 150,
          address: {
            street: 'شارع بغداد',
            building: '12',
            floor: null,
            landmark: null,
            quarter: 'الصالحية',
          },
        },
      }),
    ];
    const server = serve({
      'GET /config': CONFIG,
      'GET /admin/verifications': () => page(waiting),
      'POST /admin/verifications/v-1/decide': () => {
        waiting = [];
        return { body: check({ state: 'verified' }) };
      },
    });
    open('/checks');
    const card = await screen.findByRole('region', { name: 'فرن القلعة' });
    expect(card.textContent).toContain(en['checks.moved']);
    expect(card.textContent).toContain('150 m');
    expect(card.textContent).toContain('شارع بغداد, 12, الصالحية');
    const links = within(card).getAllByRole('link', { name: /^33\.51/ });
    expect(links.map((link) => link.textContent)).toEqual(['33.51380, 36.29850', '33.51515, 36.29850']);
    expect(links[1]?.getAttribute('href')).toContain('mlat=33.51515&mlon=36.29850');
    await userEvent.click(button(en['checks.move.approve']));
    await waitFor(() =>
      expect(screen.getByRole('status').textContent).toBe('The new place of فرن القلعة is public now.'),
    );
    expect(server.to('POST', '/admin/verifications/v-1/decide')[0]?.body).toEqual({ approve: true });
  });
  it('is on the first page as long as somebody waits', async () => {
    serve({
      'GET /config': CONFIG,
      'GET /admin/overview': { body: { ...OVERVIEW, verifications_pending: 2 } },
    });
    open('/');
    const link = await screen.findByRole('link', { name: `${en['overview.checks']}: 2` });
    expect(link.getAttribute('href')).toBe('/checks');
  });
  it('can be taken back on the page of the shop, with a reason', async () => {
    const server = serve({
      'GET /config': CONFIG,
      'GET /admin/providers/p-bakery': { body: provider({ trust: { verified: true } }) },
      'GET /admin/trace': page([]),
      'POST /admin/providers/p-bakery/unverify': { body: provider() },
    });
    open('/providers/p-bakery');
    await userEvent.click(await screen.findByRole('button', { name: en['act.unverify'] }));
    const dialog = screen.getByRole('dialog');
    await userEvent.type(within(dialog).getByLabelText(en['act.reason']), 'The shop has closed');
    await userEvent.click(within(dialog).getByRole('button', { name: en['act.unverify'] }));
    await waitFor(() =>
      expect(server.to('POST', '/admin/providers/p-bakery/unverify')[0]?.body).toEqual({
        reason: 'The shop has closed',
      }),
    );
  });
});

describe('an alias', () => {
  it('stands beside the real name in a trace and in the list of people', async () => {
    const trace = homeTrace();
    serve({
      'GET /config': CONFIG,
      'GET /admin/trace': {
        body: {
          ...trace,
          events: trace.events.map((e) => ({ ...e, giver: { ...LAYLA, alias: 'أم محمد' } })),
        },
      },
      'GET /admin/users': page([user()]),
    });
    const { unmount } = open('/trace/claim/c-1');
    const link = (await screen.findAllByRole('link', { name: 'ليلى حداد' }))[0];
    expect(link?.parentElement?.textContent).toContain('Alias: أم محمد');
    unmount();
    open('/people');
    expect((await screen.findByRole('link', { name: 'ليلى حداد' })).parentElement?.textContent).toContain(
      'أم محمد',
    );
  });
});

describe('product names, by keyboard alone', () => {
  const SAJ = product('p-saj', 'خبز صاج', 'Saj bread');
  const ROLLS = product('p-rolls', 'صمون', 'Bread rolls');
  const rows = [
    typedName('n-1', 'خبز صاج طازة', { uses: 90, similar: [SAJ, ROLLS] }),
    typedName('n-2', 'صمون حجري', { uses: 60, similar: [ROLLS] }),
    typedName('n-3', 'asdf', { uses: 5 }),
    typedName('n-4', 'كعك بسمسم', { uses: 3 }),
  ];
  const start = async (more: Parameters<typeof serve>[0] = {}) => {
    const server = serve({
      'GET /config': CONFIG,
      'GET /admin/product-names': page(rows),
      'POST /admin/product-names/n-1/link': { body: rows[0] },
      'POST /admin/product-names/n-2/link': { body: rows[1] },
      'POST /admin/product-names/n-3/ignore': { body: rows[2] },
      ...more,
    });
    open('/names');
    (await screen.findByRole('button', { name: /^خبز صاج طازة/ })).focus();
    return server;
  };
  const names = () => screen.getAllByRole('button', { name: /times by/ }).map((b) => b.textContent);
  const press = (keys: string) => userEvent.keyboard(keys);

  it('links to the second similar product and stands on the next name', async () => {
    const server = await start();
    await press('[Digit2]');
    expect(names()).toEqual(['صمون حجري', 'asdf', 'كعك بسمسم']);
    expect(document.activeElement?.textContent).toBe('صمون حجري');
    await press('[Digit1][KeyI]');
    expect(names()).toEqual(['كعك بسمسم']);
    await waitFor(() => expect(server.to('POST', '/admin/product-names/n-3/ignore')).toHaveLength(1));
    expect(server.to('POST', '/admin/product-names/n-1/link')[0]?.body).toEqual({ product_id: 'p-rolls' });
    expect(server.to('POST', '/admin/product-names/n-2/link')[0]?.body).toEqual({ product_id: 'p-rolls' });
  });
  it('makes a product out of a name: N, the English name, Enter', async () => {
    const added = product('p-new', 'خبز صاج طازة', 'Fresh saj');
    const server = await start({ 'POST /admin/products': { status: 201, body: added } });
    await press('[KeyN]');
    expect(screen.getByLabelText<HTMLInputElement>(en['names.ar']).value).toBe('خبز صاج طازة');
    expect(document.activeElement).toBe(screen.getByLabelText(en['names.en']));
    await press('Fresh saj{Enter}');
    await waitFor(() => expect(names()[0]).toBe('صمون حجري'));
    expect(document.activeElement?.textContent).toBe('صمون حجري');
    expect(server.to('POST', '/admin/products')[0]?.body).toEqual({
      name_ar: 'خبز صاج طازة',
      name_en: 'Fresh saj',
      category: 'bread',
      unit_label: null,
      from_name_id: 'n-1',
    });
  });
  it('says plainly when the product is there already, and Escape goes back to the name', async () => {
    await start({
      'POST /admin/products': apiError(422, 'VALIDATION_ERROR', { field: 'name_ar' }),
    });
    await press('[KeyN]Saj{Enter}');
    expect((await screen.findByRole('alert')).textContent).toBe(en['names.exists']);
    await press('{Escape}');
    expect(document.activeElement?.textContent).toBe('خبز صاج طازة');
  });
  it('finds a product by a few letters: L, letters, arrow, Enter', async () => {
    const server = await start({
      'GET /products': ({ query }: Asked) => ({ body: query.q === 'br' ? [SAJ, ROLLS] : [] }),
    });
    await press('[KeyL]br');
    const list = screen.getByRole('listbox');
    expect(await within(list).findAllByRole('option')).toHaveLength(2);
    await press('{ArrowDown}{Enter}');
    await waitFor(() =>
      expect(server.to('POST', '/admin/product-names/n-1/link')[0]?.body).toEqual({ product_id: 'p-rolls' }),
    );
    expect(document.activeElement?.textContent).toBe('صمون حجري');
  });
  it('brings a name back when the server refuses', async () => {
    await start({ 'POST /admin/product-names/n-1/link': apiError(404, 'NOT_FOUND') });
    await press('[Digit1]');
    expect((await screen.findByRole('alert')).textContent).toContain('خبز صاج طازة');
    expect(names()[0]).toBe('خبز صاج طازة');
  });
  it('brings a stopped product back to the suggestions', async () => {
    const server = serve({
      'GET /config': CONFIG,
      'GET /admin/products': ({ query }: Asked) => page(query.active === 'false' ? [SAJ] : [ROLLS]),
      'PATCH /admin/products/p-saj': { body: { ...SAJ, active: true } },
    });
    open('/names?state=stopped');
    const name = en['names.bringBackOne'].replace('{name}', SAJ.name_en);
    await userEvent.click(await screen.findByRole('button', { name }));
    await waitFor(() =>
      expect(server.to('PATCH', '/admin/products/p-saj')[0]?.body).toEqual({ active: true }),
    );
    await waitFor(() => expect(server.to('GET', '/admin/products')).toHaveLength(2));
    expect(screen.queryByRole('button', { name: en['names.new'] })).toBeNull();
  });
  it('fetches the next names before the last one is reached', async () => {
    const server = await start({
      'GET /admin/product-names': ({ query }: Asked) =>
        query.cursor ? page([typedName('n-9', 'برازق')]) : page(rows, 'more'),
    });
    await waitFor(() => expect(names()).toContain('برازق'));
    expect(server.to('GET', '/admin/product-names')[1]?.query).toMatchObject({
      cursor: 'more',
      state: 'new',
    });
  });
});

describe('market data', () => {
  const insights: Insights = {
    rows: 1240,
    products: [
      {
        product: product('p-saj', 'خبز صاج', 'Saj bread'),
        category: 'bread',
        offers: 90,
        handovers: 700,
        quantity: 900,
        handed: 810,
        average_price: '4500.00',
        average_discount: 42,
      },
      {
        product: null,
        category: 'sweets',
        offers: 3,
        handovers: 4,
        quantity: 9,
        handed: 4,
        average_price: null,
        average_discount: null,
      },
    ],
    unmet_searches: [{ words: 'حليب اطفال', governorate: 'SY-HL', asked: 40, unmet: 38 }],
    by_day: [{ day: '2026-12-29', offers: 4, free_offers: 1, quantity: 20, handed: 17 }],
    by_area: [
      {
        governorate: 'SY-HL',
        area: { name_ar: 'العزيزية', name_en: 'Al-Aziziyah' },
        offers: 9,
        quantity: 90,
        handed: 81,
      },
    ],
    by_hour: [{ hour: 18, offers: 30, handovers: 200 }],
  };
  afterEach(() => vi.useRealTimers());

  it('asks for the last 30 days and shows what sold, where, when and what was missing', async () => {
    vi.setSystemTime(new Date('2026-12-30T12:00:00Z'));
    const server = serve({ 'GET /config': CONFIG, 'GET /admin/insights': { body: insights } });
    open('/market');
    const sold = await screen.findByRole('table', { name: en['market.products'] });
    expect(within(sold).getByRole('row', { name: /Saj bread/ }).textContent).toContain('4,500');
    expect(within(sold).getByText(en['market.noProduct'])).toBeTruthy();
    expect(screen.getByRole('table', { name: en['market.unmet'] }).textContent).toContain('حليب اطفال');
    expect(screen.getByRole('table', { name: en['market.areas'] }).textContent).toContain('Al-Aziziyah');
    expect(screen.getByText('18:00: 200')).toBeTruthy();
    expect(screen.getByText('Tuesday 29/12: 17')).toBeTruthy();
    expect(server.to('GET', '/admin/insights')[0]?.query).toEqual({ from: '2026-12-01', to: '2026-12-30' });
  });
  it('says so when no month is closed yet', async () => {
    serve({
      'GET /config': CONFIG,
      'GET /admin/insights': { body: insights },
      'GET /admin/insights/export': apiError(422, 'VALIDATION_ERROR', { field: 'from' }),
    });
    open('/market');
    await userEvent.click(await screen.findByRole('button', { name: en['trace.exportCsv'] }));
    expect((await screen.findByRole('alert')).textContent).toBe(en['market.noMonth']);
  });
  it('exports whole closed months and keeps the mark that Excel needs', async () => {
    vi.setSystemTime(new Date('2026-12-30T12:00:00Z'));
    const server = serve({
      'GET /config': CONFIG,
      'GET /admin/insights': { body: insights },
      'GET /admin/insights/export': { body: 'month,category' },
    });
    const saved: Blob[] = [];
    vi.stubGlobal(
      'URL',
      Object.assign(URL, {
        createObjectURL: (b: Blob) => (saved.push(b), 'blob:'),
        revokeObjectURL: () => {},
      }),
    );
    open('/market');
    expect((await screen.findByText(/added up in a line called "other"/)).tagName).toBe('P');
    await userEvent.selectOptions(screen.getByLabelText(en['market.firstMonth']), 'September 2026');
    await userEvent.selectOptions(screen.getByLabelText(en['market.group']), en['group.area']);
    await userEvent.click(button(en['trace.exportCsv']));
    await waitFor(() => expect(saved).toHaveLength(1));
    expect(server.to('GET', '/admin/insights/export')[0]?.query).toEqual({
      from: '2026-09-01',
      to: '2026-11-30',
      group: 'area',
    });
    expect([...new Uint8Array((await saved[0]?.arrayBuffer()) ?? [])].slice(0, 3)).toEqual([
      0xef, 0xbb, 0xbf,
    ]);
  });
});
