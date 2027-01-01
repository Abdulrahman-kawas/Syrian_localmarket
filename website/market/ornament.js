// The ornament behind a page: first its lines are drawn, one after the other, then a soft light wanders behind them, seen only through the lines.
// Without movement (device setting) the finished ornament stands still.
import { $, h } from './ui.js';

// One tile of 160: a star in the middle, its points, and a small star in every corner. The same drawing as img/ornament.svg.
const POINT = ['M80 0L59.1 24.5', 'M80 0L59.1 -24.5', 'M67 15.2L30.4 0L15.2 6.3', 'M67 -15.2L30.4 0L15.2 -6.3'], TURN = [0, 45, 90, 135, 180, 225, 270, 315];
const STARS = ['M25.3 0L17.9 7.4V17.9H7.4L0 25.3L-7.4 17.9H-17.9V7.4L-25.3 0L-17.9 -7.4V-17.9H-7.4L0 -25.3L7.4 -17.9H17.9V-7.4Z', 'M25.3 0L23.4 23.4L0 25.3L-23.4 23.4L-25.3 0L-23.4 -23.4L0 -25.3L23.4 -23.4Z'];
let made = 0;
/** cut: instead of shining through a mask, which has to be cut anew for every picture on the screen, the light lies under a finished tile in the
    colour of the page, with the lines cut out of it (img/veil-*.svg). Only the light moves. It needs a ground in the plain colour of the sky. */
export function ornament({ cut = false } = {}) {
  const id = `tile${++made}`, line = (d, at, move) => `<path pathLength="1" d="${d}"${move ? ` transform="${move}"` : ''} style="--at:${at}ms"/>`;
  // the middle of the first tile lies on the upper edge, in the middle of the page, as with the mask of the light
  const half = (x, y, late) => `<g transform="translate(${x} ${y})">${TURN.map((a, i) => POINT.map((d, k) => line(d, late + i * 110 + (k > 1 ? 0 : 420), `rotate(${a})`)).join('')).join('')}</g>`;
  const star = (x, y, late) => `<g transform="translate(${x} ${y})">${STARS.map((d, i) => line(d, late + 700 + i * 260)).join('')}</g>`;
  const box = h('div.orn', { 'aria-hidden': 'true' });
  box.innerHTML = `<svg><defs><pattern id="${id}" x="50%" width="200" height="200" patternUnits="userSpaceOnUse" patternTransform="translate(-100 0)"><g transform="scale(1.25)" fill="none" stroke="currentColor" stroke-width="3" stroke-linejoin="round" stroke-linecap="round">${[[0, 0], [160, 0], [0, 160], [160, 160]].map(([x, y]) => half(x, y, 0)).join('')}${star(80, 80, 0)}</g></pattern></defs><rect width="100%" height="100%" fill="url(#${id})"/></svg><div class="behind"><i></i><i></i></div>`;
  if (cut) { box.classList.add('cut'); $('.behind', box).after(h('div.veil')); for (const n of ['day', 'night']) new Image().src = `img/veil-${n}.svg`; }  // both tiles are there before the page changes its colours
  return box;
}
