import { contrast, mix } from '@/theme/color';
import { governorates } from '@/theme/governorates';
import { looks } from '.';
import { ablaqParts } from './ablaq/parts';
import type { Scheme } from './types';

const schemes: Scheme[] = ['light', 'dark'];

/** Every look has to pass all of this, whoever draws it. */
describe.each(Object.entries(looks))('look %s', (name, look) => {
  it('is registered under its own name', () => expect(look.name).toBe(name));

  describe.each(schemes)('%s', (scheme) => {
    const c = look.colors[scheme];
    const grounds = ['ground', 'band', 'raised'] as const;

    it.each(grounds)('has readable words on %s', (ground) => {
      for (const ink of ['ink', 'inkSoft', 'ok', 'urgent', 'danger'] as const) {
        expect([ink, contrast(c[ink], c[ground]) >= 4.5]).toEqual([ink, true]);
      }
      expect(contrast(c.control, c[ground])).toBeGreaterThanOrEqual(3);
    });
    it('has readable main buttons and number tiles', () => {
      expect(contrast(c.onStrong, c.strong)).toBeGreaterThanOrEqual(4.5);
      expect(contrast(c.onTile, c.tile)).toBeGreaterThanOrEqual(7);
      expect(contrast(c.ink, c.pressed)).toBeGreaterThanOrEqual(4.5);
    });
    it('has a map whose names can be read everywhere', () => {
      const { label, labelSoft, border, ...grounds } = look.map[scheme];
      for (const [ground, colour] of Object.entries(grounds)) {
        if (ground === 'edge') continue;
        expect([ground, contrast(label, colour) >= 4.5]).toEqual([ground, true]);
        expect([ground, contrast(labelSoft, colour) >= 4.5]).toEqual([ground, true]);
      }
      expect(contrast(border, look.map[scheme].land)).toBeGreaterThanOrEqual(3);
    });
    it.each(governorates.map((g) => g.code))('keeps %s readable', (code) => {
      const tint = look.tint(code, scheme);
      expect(contrast(tint.onDeep, tint.deep)).toBeGreaterThanOrEqual(4.5);
      // The pattern is thin lines, but large words can lie across them.
      expect(contrast(tint.onDeep, tint.pattern)).toBeGreaterThanOrEqual(3);
      expect(contrast(tint.onSoft, tint.soft)).toBeGreaterThanOrEqual(4.5);
      for (const ground of grounds) {
        expect([ground, contrast(tint.accent, c[ground]) >= 4.5]).toEqual([ground, true]);
      }
    });
  });

  it('gives every governorate its own colour', () => {
    const deep = governorates.map((g) => look.tint(g.code, 'light').deep);
    expect(new Set(deep).size).toBe(14);
  });
  it('can be pressed with a thumb', () => {
    expect(look.size.touch).toBeGreaterThanOrEqual(44);
    expect(look.size.button).toBeGreaterThanOrEqual(52);
    expect(look.size.tab).toBeGreaterThanOrEqual(56);
    expect(look.size.handoverKey).toBeGreaterThanOrEqual(76);
    expect(look.filters).toBeGreaterThanOrEqual(44);
  });
  it('leaves the list most of a small screen', () => {
    expect(look.home.open).toBeLessThanOrEqual(112);
    expect(look.home.closed).toBeLessThanOrEqual(look.home.open);
  });
  it('uses only fonts it loads, and lets words grow', () => {
    for (const [variant, style] of Object.entries(look.type)) {
      expect([variant, style.fontFamily in look.fonts]).toEqual([variant, true]);
      expect(style.lineHeight).toBeGreaterThan(style.fontSize);
      if (!['key', 'tile', 'live'].includes(variant)) expect(style.max).toBeGreaterThanOrEqual(1.3);
    }
    expect(look.type.meta.fontSize).toBeGreaterThanOrEqual(13);
  });
});

it('draws every part', () => {
  for (const part of Object.values(ablaqParts)) expect(typeof part).toBe('function');
});

it('measures and mixes colours', () => {
  expect(contrast('#000000', '#FFFFFF')).toBe(21);
  expect(contrast('#767676', '#FFFFFF')).toBeCloseTo(4.54, 2);
  // Half the light, not half the number.
  expect(mix('#000000', '#FFFFFF', 0.5)).toBe('#BCBCBC');
  expect(mix('#102030', '#FFFFFF', 0)).toBe('#102030');
});
