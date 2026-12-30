// Renders design/art.mjs into the image files the app ships. Run after changing a drawing: npm run assets
import { Buffer } from 'node:buffer';
import { mkdir, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import sharp from 'sharp';
import { category, dish, motif, pic } from '../design/art.mjs';

const OUT = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'assets');
const DENSITIES = [1, 2, 3];
const svg = (w, h, body, view = `0 0 ${w} ${h}`) =>
  `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}" viewBox="${view}">${body}</svg>`;
const suffix = (d) => (d === 1 ? '' : `@${d}x`);
const raster = (markup, w, h) =>
  sharp(Buffer.from(markup), { density: 72 }).resize(Math.round(w), Math.round(h));

/** The locking joint. Same curve as src/components/jointPath.ts. */
const joint = (h, d, x) =>
  `L${x} ${h * 0.26}C${x} ${h * 0.37} ${x + d * 0.3} ${h * 0.335} ${x + d * 0.62} ${h * 0.335}` +
  `C${x + d * 1.14} ${h * 0.335} ${x + d * 1.14} ${h * 0.665} ${x + d * 0.62} ${h * 0.665}` +
  `C${x + d * 0.3} ${h * 0.665} ${x} ${h * 0.63} ${x} ${h * 0.74}L${x} ${h}`;

/** Motifs ship as white-on-transparent tiles; the app tints them. */
async function motifs() {
  for (const [name, body] of Object.entries(motif)) {
    const [, cut = ''] = body.match(/<g data-cut="1">([\s\S]*?)<\/g>/) ?? [];
    const solid = body.replace(/<g data-cut="1">[\s\S]*?<\/g>/, '').replaceAll('currentColor', '#fff');
    const mask = cut
      ? `<mask id="k" maskUnits="userSpaceOnUse" x="0" y="0" width="64" height="64"><rect width="64" height="64" fill="#fff"/><g stroke="#000" stroke-width="2.5" fill="none">${cut}</g></mask>`
      : '';
    const markup = (px) =>
      svg(
        px,
        px,
        `${mask}<g fill="none" stroke="#fff" stroke-width="2.2"${cut ? ' mask="url(#k)"' : ''}>${solid}</g>`,
        '0 0 64 64',
      );
    for (const d of DENSITIES) {
      const px = 63 * d;
      await raster(markup(px), px, px)
        .png({ compressionLevel: 9 })
        .toFile(path.join(OUT, 'motifs', `${name}${suffix(d)}.png`));
    }
  }
}

async function drawings() {
  const food = [
    ...Object.entries(category),
    ...Object.entries(dish).map(([name, body]) => [`dish_${name}`, body]),
  ];
  for (const [name, body] of food) {
    await raster(svg(360, 360, body, '0 0 120 120'), 360, 360)
      .webp({ quality: 85, alphaQuality: 95 })
      .toFile(path.join(OUT, 'food', `${name}.webp`));
  }
  for (const [digit, body] of Object.entries(pic)) {
    await raster(svg(288, 288, body, '0 0 48 48'), 288, 288)
      .webp({ quality: 90, alphaQuality: 95 })
      .toFile(path.join(OUT, 'pictos', `p${digit}.webp`));
  }
}

const BASALT = '#253035';
const STONE = '#ECEEEB';
const COURSE = ['#86CBBE', '#F6B26B', '#E0A3B4', '#E7CF87'];

/** Two stones, one joint, and a course of four governorate colours. `inset` keeps clear of Android's round mask. */
function mark(size, inset, { ground, mono = false } = {}) {
  const s = size - inset * 2;
  const x = inset;
  const top = inset + s * (mono ? 0.12 : 0.1);
  const h = s * 0.56;
  const w = s * 0.92;
  const left = x + (s - w) / 2;
  const mid = left + w * 0.56;
  const curve = joint(h, -w * 0.17, 0);
  const gap = s * 0.012;
  const courseY = top + h + s * 0.06;
  const cw = w / COURSE.length;
  const light = mono ? '#fff' : STONE;
  const dark = mono ? '#fff' : '#8FA0A3';
  return (
    (ground ? `<rect width="${size}" height="${size}" fill="${ground}"/>` : '') +
    `<g transform="translate(${mid - gap} ${top})"><path d="M${-(mid - left) + gap} 0H0${curve}H${-(mid - left) + gap}Z" fill="${light}"/></g>` +
    `<g transform="translate(${mid + gap} ${top})"><path d="M${left + w - mid - gap} 0H0${curve}H${left + w - mid - gap}Z" fill="${dark}"${mono ? ' opacity=".55"' : ''}/></g>` +
    COURSE.map(
      (c, i) =>
        `<rect x="${left + i * cw + (i ? gap : 0)}" y="${courseY}" width="${cw - (i ? gap : 0) - (i < 3 ? gap : 0)}" height="${s * 0.16}" fill="${mono ? '#fff' : c}"/>`,
    ).join('')
  );
}

async function appImages() {
  const write = (name, size, body) =>
    raster(svg(size, size, body), size, size)
      .png({ compressionLevel: 9 })
      .toFile(path.join(OUT, 'images', name));
  await write('icon.png', 1024, mark(1024, 110, { ground: BASALT }));
  await write('android-icon-foreground.png', 1024, mark(1024, 270));
  await write('android-icon-background.png', 1024, `<rect width="1024" height="1024" fill="${BASALT}"/>`);
  await write('android-icon-monochrome.png', 1024, mark(1024, 270, { mono: true }));
  await write('splash-icon.png', 512, mark(512, 20));
  await write('favicon.png', 48, mark(48, 3, { ground: BASALT }));
  await write('notification-icon.png', 96, mark(96, 8, { mono: true }));
}

for (const dir of ['motifs', 'food', 'pictos', 'images'])
  await mkdir(path.join(OUT, dir), { recursive: true });
await Promise.all([motifs(), drawings(), appImages()]);

// Contact sheet for reviewing the art; not shipped.
if (process.argv.includes('--sheet')) {
  const cell = 200;
  const items = [
    ...Object.keys(dish).map((k) => `food/dish_${k}.webp`),
    ...Object.keys(category).map((k) => `food/${k}.webp`),
    ...Object.keys(pic).map((k) => `pictos/p${k}.webp`),
    'images/icon.png',
    'images/splash-icon.png',
    'images/android-icon-foreground.png',
    'images/favicon.png',
  ];
  const cols = 7;
  const tiles = await Promise.all(
    items.map(async (f, i) => ({
      input: await sharp(path.join(OUT, f)).resize(180, 180).toBuffer(),
      left: (i % cols) * cell + 10,
      top: Math.floor(i / cols) * cell + 10,
    })),
  );
  const sheet = await sharp({
    create: {
      width: cols * cell,
      height: Math.ceil(items.length / cols) * cell,
      channels: 4,
      background: '#B9C4C0',
    },
  })
    .composite(tiles)
    .png()
    .toBuffer();
  await writeFile(process.argv[process.argv.indexOf('--sheet') + 1], sheet);
}
