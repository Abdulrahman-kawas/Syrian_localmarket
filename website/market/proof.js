// The number and the QR code that the receiver shows. Byte for byte as in docs/CONTRACT.md, section 8.
const ascii = new TextEncoder(), B32 = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ234567';
export const bytes = (s) => Uint8Array.from(atob(s.replace(/-/g, '+').replace(/_/g, '/')), (c) => c.charCodeAt(0));
const u32 = (b) => new DataView(b.buffer, b.byteOffset).getUint32(0);
export const keyOf = (raw) => crypto.subtle.importKey('raw', raw, { name: 'HMAC', hash: 'SHA-256' }, false, ['sign']);
const H = async (key, text) => new Uint8Array(await crypto.subtle.sign('HMAC', key, ascii.encode(text)));

export const stepOf = (ms) => Math.floor(ms / 60000);
export const numberAt = async (key, step) => String(u32(await H(key, `lm1|num|${step}`)) % 9000 + 1000);
export async function qrText(token, key, step) {
  const raw = new Uint8Array(118); raw.set(token); new DataView(raw.buffer).setUint32(104, step); raw.set((await H(key, `lm1|qr|${step}`)).slice(0, 10), 108);
  let bits = 0, acc = 0, out = 'LM1:';
  for (const byte of raw) { acc = acc << 8 | byte; bits += 8; while (bits >= 5) { out += B32[acc >>> (bits -= 5) & 31]; } acc &= (1 << bits) - 1; }
  return bits ? out + B32[acc << (5 - bits) & 31] : out;
}
