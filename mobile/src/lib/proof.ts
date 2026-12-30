/**
 * Handover codes, byte for byte as in docs/CONTRACT.md section 9. Both this file and the backend are tested
 * against docs/contract/vectors.json: change them only together.
 */
import { ed25519 } from '@noble/curves/ed25519.js';
import { hmac } from '@noble/hashes/hmac.js';
import { sha256 } from '@noble/hashes/sha2.js';

const ascii = (s: string) => Uint8Array.from(s, (c) => c.charCodeAt(0));
const H = (key: Uint8Array, msg: string) => hmac(sha256, key, ascii(msg));
const u32 = (b: Uint8Array, o = 0) => ((b[o] << 24) | (b[o + 1] << 16) | (b[o + 2] << 8) | b[o + 3]) >>> 0;
const B32 = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ234567';
const B64 = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_';

/** Steps last one minute and are counted on the server's clock. */
export const STEP_SECONDS = 60;
export const stepOf = (serverUnixSeconds: number) => Math.floor(serverUnixSeconds / STEP_SECONDS);

export const liveNumber = (liveKey: Uint8Array, step: number) =>
  String((u32(H(liveKey, `lm1|num|${step}`)) % 9000) + 1000);

export function fromBase64Url(text: string): Uint8Array {
  const out = new Uint8Array(Math.floor((text.length * 3) / 4));
  let bits = 0;
  let acc = 0;
  let n = 0;
  for (const ch of text) {
    const value = B64.indexOf(ch);
    if (value < 0) throw new Error('not base64url');
    acc = (acc << 6) | value;
    bits += 6;
    if (bits >= 8) {
      out[n++] = (acc >>> (bits - 8)) & 255;
      bits -= 8;
    }
    acc &= (1 << bits) - 1;
  }
  return out;
}

export function qrText(token104: Uint8Array, liveKey: Uint8Array, step: number): string {
  const raw = new Uint8Array(118);
  raw.set(token104, 0);
  new DataView(raw.buffer).setUint32(104, step, false);
  raw.set(H(liveKey, `lm1|qr|${step}`).slice(0, 10), 108);
  let bits = 0;
  let acc = 0;
  let out = 'LM1:';
  for (const byte of raw) {
    acc = (acc << 8) | byte;
    bits += 8;
    while (bits >= 5) {
      out += B32[(acc >>> (bits - 5)) & 31];
      bits -= 5;
    }
    acc &= (1 << bits) - 1;
  }
  return bits ? out + B32[(acc << (5 - bits)) & 31] : out;
}

export interface ParsedQr {
  kid: number;
  claimId: string;
  listingId: string;
  quantity: number;
  holdExpiresUnix: number;
  step: number;
}

/** null when the text is not ours or the signature does not verify. */
export function parseQr(text: string, keys: Record<number, Uint8Array>): ParsedQr | null {
  if (!/^LM1:[A-Z2-7]{189}$/.test(text)) return null;
  const raw = new Uint8Array(118);
  let bits = 0;
  let acc = 0;
  let n = 0;
  for (const ch of text.slice(4)) {
    acc = (acc << 5) | B32.indexOf(ch);
    bits += 5;
    if (bits >= 8) {
      raw[n++] = (acc >>> (bits - 8)) & 255;
      bits -= 8;
    }
    acc &= (1 << bits) - 1;
  }
  const body = raw.slice(0, 40);
  const key = keys[raw[1]];
  if (raw[0] !== 1 || !key) return null;
  const msg = new Uint8Array(50);
  msg.set(ascii('lm1|claim|'), 0);
  msg.set(body, 10);
  if (!ed25519.verify(raw.slice(40, 104), msg, key)) return null;
  const hex = (b: Uint8Array) => Array.from(b, (x) => x.toString(16).padStart(2, '0')).join('');
  const uuid = (b: Uint8Array) => hex(b).replace(/^(.{8})(.{4})(.{4})(.{4})(.{12})$/, '$1-$2-$3-$4-$5');
  const view = new DataView(raw.buffer);
  return {
    kid: raw[1],
    claimId: uuid(raw.slice(2, 18)),
    listingId: uuid(raw.slice(18, 34)),
    quantity: view.getUint16(34, false),
    holdExpiresUnix: view.getUint32(36, false),
    step: view.getUint32(104, false),
  };
}
