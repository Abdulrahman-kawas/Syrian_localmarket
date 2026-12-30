import { amount, calendarDay, localPhone, phoneText, shopPhone, syrianPhone } from './validate';

describe('phone numbers', () => {
  it.each(['0933123456', '0933 123 456', '٠٩٣٣١٢٣٤٥٦', '+963933123456', '00963 933-123-456', '963933123456'])(
    'reads %s',
    (text) => expect(syrianPhone(text)).toBe('+963933123456'),
  );
  it.each(['', '093312345', '09331234567', '0212223333', '+49 151 1234567', 'رقمي'])('refuses %j', (text) =>
    expect(syrianPhone(text)).toBeNull(),
  );
  it('lets a shop have a landline', () => {
    expect(shopPhone('٠٢١ ٢٢٢ ٣٣٣٣')).toBe('+963212223333');
    expect(shopPhone('011-222-3344')).toBe('+963112223344');
    expect(shopPhone('0933123456')).toBe('+963933123456');
    expect(shopPhone('+49 30 123456')).toBeNull();
    expect(shopPhone('02122')).toBeNull();
  });
  it('shows them the way they are said, held together from left to right', () => {
    expect(localPhone('+963933123456')).toBe('0933123456');
    expect(phoneText('+963933123456')).toBe('\u20660933 123 456\u2069');
    expect(phoneText('+963212223333')).toBe('\u2066021 222 3333\u2069');
    // What is shown can be typed back in.
    expect(shopPhone(phoneText('+963212223333'))).toBe('+963212223333');
  });
});

describe('amounts and days', () => {
  it('reads Arabic digits and separators', () => {
    expect(amount('١٬٢٥٠٫٥٠')).toBe(1250.5);
    expect(amount(' 40 ')).toBe(40);
    expect(amount('40.123')).toBeNull();
    expect(amount('-4')).toBeNull();
    expect(amount('')).toBeNull();
  });
  it('knows which days exist', () => {
    expect(calendarDay('3', '1', '27')).toBe('2027-01-03');
    expect(calendarDay('29', '2', '2028')).toBe('2028-02-29');
    expect(calendarDay('29', '2', '2027')).toBeNull();
    expect(calendarDay('31', '4', '2027')).toBeNull();
    expect(calendarDay('', '1', '2027')).toBeNull();
  });
});
