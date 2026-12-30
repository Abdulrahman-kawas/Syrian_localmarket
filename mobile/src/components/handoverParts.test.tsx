import { fireEvent, render, screen } from '@testing-library/react-native';
import { ar } from '@/i18n/ar';
import { usePreferences } from '@/state/preferences';
import { ThemeProvider } from '@/theme/ThemeProvider';
import { card, freeCard } from '@/test/fixtures';
import { CodeEntry } from './CodeEntry';
import { NumberTiles } from './NumberTiles';
import { OfferRow } from './OfferRow';
import { arrangeTiles, leadDigit } from './pictos';
import { courseState } from './timeCourse';

const show = (node: React.ReactElement) => render(<ThemeProvider>{node}</ThemeProvider>);
const CODES = ['9120', '1822', '5471', '3075', '7333', '2904', '8216', '4821', '6009'];

afterEach(() => usePreferences.getState().update({ language: 'ar', digits: 'latn' }));

describe('nine numbers', () => {
  it('always lie where the phone’s keys lie', () => {
    expect(
      arrangeTiles(CODES)
        ?.map((code) => code[0])
        .join(''),
    ).toBe('123456789');
  });
  it('are refused when a picture would be missing or shown twice', () => {
    expect(arrangeTiles(CODES.slice(1))).toBeNull();
    expect(arrangeTiles([...CODES.slice(1), '1999'])).toBeNull();
    expect(leadDigit('0123')).toBeNull();
  });
  it('send the pressed number in Latin digits, whatever digits are shown', async () => {
    usePreferences.getState().update({ digits: 'arab' });
    const pick = jest.fn();
    await show(<NumberTiles codes={CODES} onPick={pick} />);
    await fireEvent.press(screen.getByRole('button', { name: /٤ ٨ ٢ ١/ }));
    expect(pick).toHaveBeenCalledWith('4821');
  });
});

describe('typing a number', () => {
  it('fills up digit by digit and reports the last one', async () => {
    const [change, complete] = [jest.fn(), jest.fn()];
    await show(<CodeEntry value="12345" length={6} onChange={change} onComplete={complete} />);
    await fireEvent.press(screen.getByRole('button', { name: '6' }));
    expect(change).toHaveBeenCalledWith('123456');
    expect(complete).toHaveBeenCalledWith('123456');
  });
  it('erases one digit, and takes none while it is sending', async () => {
    const change = jest.fn();
    const view = await show(<CodeEntry value="12" length={6} onChange={change} />);
    await fireEvent.press(screen.getByRole('button', { name: ar['control.erase'] }));
    expect(change).toHaveBeenCalledWith('1');
    change.mockClear();
    await view.rerender(
      <ThemeProvider>
        <CodeEntry value="12" length={6} onChange={change} disabled />
      </ThemeProvider>,
    );
    await fireEvent.press(screen.getByRole('button', { name: '6' }));
    expect(change).not.toHaveBeenCalled();
  });
});

describe('an offer in the list', () => {
  const now = new Date('2026-05-10T13:00:00Z');
  it('is read out as one sentence with both prices', async () => {
    const open = jest.fn();
    await show(<OfferRow card={card()} index={0} now={now} onPress={open} />);
    const row = screen.getByRole('button', { name: /خبز تنّور، ربطة.*فرن الأمل.*40.*80/ });
    await fireEvent.press(row);
    expect(open).toHaveBeenCalledWith(card().id);
  });
  it('never names a home, and says that nothing is to be paid', async () => {
    await show(<OfferRow card={freeCard()} index={0} now={now} onPress={() => {}} />);
    expect(screen.getByRole('button', { name: new RegExp(ar['offers.noMoney']) })).toBeTruthy();
    expect(screen.queryByText(/ل\.س/)).toBeNull();
  });
  it('shows the expiry date whenever there is one, near or far', async () => {
    const expiry = (expiry_date: string | null) =>
      show(<OfferRow card={card({ expiry_date })} index={0} now={now} onPress={() => {}} />);
    await expiry('2026-05-14');
    expect(screen.getByText(/14\/5/)).toBeTruthy();
    await expiry('2026-09-01');
    expect(screen.getByText(/1\/9/)).toBeTruthy();
    await expiry(null);
    expect(screen.queryByText(new RegExp(ar['offers.expiry'].split(' ')[0]!))).toBeNull();
  });
});

describe('time left as steps', () => {
  const start = new Date('2026-05-10T10:00:00Z');
  const at = (minutes: number) => new Date(start.getTime() + minutes * 60_000);
  it('is full at first, never empty while open, empty at the end', () => {
    expect(courseState(start, at(480), at(0))).toMatchObject({ left: 8, urgent: false });
    expect(courseState(start, at(480), at(479)).left).toBe(1);
    expect(courseState(start, at(480), at(480)).left).toBe(0);
  });
  it('becomes urgent in the last hour, or the last quarter of something short', () => {
    expect(courseState(start, at(480), at(419)).urgent).toBe(false);
    expect(courseState(start, at(480), at(421)).urgent).toBe(true);
    expect(courseState(start, at(60), at(30)).urgent).toBe(false);
    expect(courseState(start, at(60), at(46)).urgent).toBe(true);
  });
});
