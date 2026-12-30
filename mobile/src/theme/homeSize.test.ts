import { homeSize } from './homeSize';
import { filters, home, type } from './tokens';

describe('the head of the home screen', () => {
  it('is as designed at the usual text size', () => {
    expect(homeSize(1)).toEqual({ ...home, filters });
    expect(homeSize(0.85)).toEqual({ ...home, filters });
  });
  it('leaves the governorate’s name and the summary their full height at every text size', () => {
    for (const scale of [1.15, 1.3, 1.5, 2]) {
      const size = homeSize(scale);
      const name = type.place.lineHeight * Math.min(scale, type.place.max);
      expect(size.closed - home.closed).toBeGreaterThanOrEqual(Math.floor(name - type.place.lineHeight));
      expect(size.open - size.closed).toBeGreaterThanOrEqual(type.metaBold.lineHeight * 2 * scale);
      expect(size.filters).toBeGreaterThan(type.bodyBold.lineHeight * scale);
    }
  });
});
