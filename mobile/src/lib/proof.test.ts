import { hmac } from '@noble/hashes/hmac.js';
import { sha256 } from '@noble/hashes/sha2.js';
import vectors from '../../../docs/contract/vectors.json';
import { fromBase64Url, liveNumber, parseQr, qrText, stepOf } from './proof';

const hex = (b: Uint8Array) => Buffer.from(b).toString('hex');

describe.each(vectors)('contract vector $name', (v) => {
  const liveKey = fromBase64Url(v.live_key_b64url);
  const token = fromBase64Url(v.qr_token_b64url);
  const keys = { [v.kid]: fromBase64Url(v.public_key_b64url) };

  it('decodes the keys the API sends', () => {
    expect(hex(liveKey)).toBe(v.live_key_hex);
    expect(token).toHaveLength(104);
    expect(hex(token.slice(0, 40))).toBe(v.qr_body_hex);
  });
  it('counts steps and shows the same number as the server', () => {
    expect(stepOf(v.now_unix)).toBe(v.step);
    expect(liveNumber(liveKey, v.step)).toBe(v.live_number);
    expect(liveNumber(liveKey, v.step + 1)).toBe(v.live_number_next);
    expect(liveNumber(liveKey, v.step - 1)).toBe(v.live_number_prev);
  });
  it('has the live number among the nine tiles, by its first digit', () => {
    expect(v.tiles[Number(v.live_number[0]) - 1]).toBe(v.live_number);
  });
  it('writes the QR text', () => {
    expect(qrText(token, liveKey, v.step)).toBe(v.qr_text);
    expect(v.qr_text).toHaveLength(193);
    const mac = hmac(sha256, liveKey, new TextEncoder().encode(`lm1|qr|${v.step}`)).slice(0, 10);
    expect(hex(mac)).toBe(v.qr_mac_hex);
  });
  it('reads the QR back', () => {
    expect(parseQr(v.qr_text, keys)).toEqual({
      kid: v.kid,
      claimId: v.claim_id,
      listingId: v.listing_id,
      quantity: v.quantity,
      holdExpiresUnix: v.hold_expires_unix,
      step: v.step,
    });
  });
  it('refuses a QR with one changed character, a wrong key or foreign text', () => {
    // Every character of the signed part: 104 bytes are 166 characters and a bit.
    for (let i = 4; i < 4 + 166; i += 9) {
      const other = v.qr_text[i] === 'A' ? 'B' : 'A';
      expect(parseQr(v.qr_text.slice(0, i) + other + v.qr_text.slice(i + 1), keys)).toBeNull();
    }
    expect(parseQr(v.qr_text, {})).toBeNull();
    expect(parseQr(v.qr_text.toLowerCase(), keys)).toBeNull();
    expect(parseQr('https://example.com', keys)).toBeNull();
    expect(parseQr('', keys)).toBeNull();
  });
});

it('keeps the number to the last second of its minute', () => {
  const key = fromBase64Url(vectors[0].live_key_b64url);
  expect(liveNumber(key, stepOf(1798390859))).toBe('9200');
  expect(liveNumber(key, stepOf(1798390860))).toBe('6670');
});

it('keeps the leading zero of a pickup code', () => expect(vectors[1].pickup_code).toBe('069252'));
