// Syria as 14 blocks. The more offers, the higher. They rise under the mouse, and a press sends a wave through the country.
// Needs scene.js (own WebGL) and strings.js (GOVS). Without WebGL the same outlines are drawn flat.
import { SHAPES, SHEET } from './syria.js';
import { CODES } from './words.js';

const W = 3.3, at = (x, y) => [(x / SHEET[0] - .5) * W, (y - SHEET[1] / 2) / SHEET[0] * W], calm = matchMedia('(prefers-reduced-motion: reduce)');
const rgb = (hex) => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255);
const rings = Object.fromEntries(CODES.map((c) => [c, SHAPES[c][0].split('Z').filter(Boolean).map((r) => r.slice(1).split('L').map((p) => at(...p.trim().split(/[ ,]+/).map(Number))))]));
const inside = ([x, z], ring) => { let hit = false; for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) { const [a, b] = ring[i], [c, d] = ring[j]; if (b > z !== d > z && x < (c - a) * (z - b) / (d - b) + a) hit = !hit; } return hit; };
const BLOCK = .1;
// Inlaid like the wood of Damascus: greens, pearl and brass, no two neighbours alike. In the order of GOVS.
const MOSAIC = ['#D9AE4C', '#0F6B52', '#1E8A68', '#E9F2E8', '#8FD3A8', '#2C9C9A', '#BFE6C8', '#E6CF8E', '#C4E6CE', '#47A878', '#DDB863', '#A9DDB5', '#F0E2B8', '#2C9C9A'];

export function syria(box, { onPick, name }) {
  const canvas = box.querySelector('canvas'), labels = box.querySelector('.names');
  let chosen = null, over = null, counts = {}, scene = null, shot = null, asked = false, seen = false, last = 0, mouse = null, yaw = 0, pitch = .98, turn = 0, drag = null, near = 0, lamp = 0;
  const parts = CODES.map((code, i) => { const [, x, y] = SHAPES[code], b = document.createElement('button'); b.type = 'button'; b.append(document.createElement('span'), document.createElement('b')); b.addEventListener('click', () => press(code)); b.addEventListener('pointerenter', () => { over = code; ask(); }); b.addEventListener('focus', () => { over = code; ask(); }); b.addEventListener('blur', () => { over = null; ask(); }); labels.append(b); return { code, i, at: at(x, y), b, high: .2, want: .2, lift: 0, v: 0, born: 0, w: 0, h: 0, tint: rgb(MOSAIC[i]), inlay: rgb(MOSAIC[i]).reduce((a, b) => a + b) > 1.75 ? [.02, .22, .16] : [1, 1, 1] }; });

  function wave(code) { const [x, z] = parts[CODES.indexOf(code)].at; for (const p of parts) setTimeout(() => { p.v += .85 * Math.exp(-Math.hypot(p.at[0] - x, p.at[1] - z) * .8); ask(); }, Math.hypot(p.at[0] - x, p.at[1] - z) * 260); }
  function press(code) { if (!calm.matches) wave(code); onPick(code === chosen ? null : code); }
  const ask = () => { if (!asked && seen) { asked = true; requestAnimationFrame(draw); } };

  function draw(now) {
    asked = false; if (!scene || scene.lost()) return;
    const dt = Math.min(.034, (now - last) / 1000 || .016); last = now; let busy = false;
    const go = (from, to, speed) => { if (Math.abs(to - from) < .0008 || calm.matches) return to; busy = true; return from + (to - from) * Math.min(1, dt * speed); };
    for (const p of parts) {
      const goal = p.code === chosen ? .14 : p.code === over ? .1 : 0;
      if (calm.matches) { p.lift = goal; p.v = 0; } else { p.v += ((goal - p.lift) * 190 - p.v * 15) * dt; p.lift += p.v * dt; if (Math.abs(p.v) + Math.abs(goal - p.lift) > .002) busy = true; }
      p.high = go(p.high, p.want, 5); p.born = go(p.born, 1, 6);
    }
    yaw = go(yaw, turn + (mouse ? (mouse[0] - .5) * -.3 : 0), 6); const room = canvas.clientHeight / canvas.clientWidth, top = Math.min(.24, 62 / canvas.clientHeight), steep = Math.min(1.24, .92 + Math.max(0, room - .62) * .7); pitch = go(pitch, steep + (mouse ? (mouse[1] - .5) * .16 : 0), 6); near = go(near, chosen ? 1 : 0, 4); lamp = go(lamp, mouse ? .5 : 0, 7);
    const focus = parts.find((p) => p.code === (chosen ?? ''))?.at ?? focus0; focus0 = focus; const look = [-.2 + focus[0] * .22 * near, .05, .16 + focus[1] * .22 * near];
    const spot = mouse && shot ? shot.ground(...mouse, .15) : spot0; spot0 = spot;
    shot = scene.draw({ items: parts.map((p) => ({ mesh: p.code, kind: 6, tint: p.tint, inlay: p.inlay, ink: p.inlay[0] < .5 ? .16 : .06, art: `img/motif_${GOVS[p.i][0]}.png`, at: M3.chain(M3.move(0, Math.max(-.02, p.lift) - (1 - p.born) * .25, 0), M3.size(1, p.high / BLOCK * p.born + .001, 1)) })),
      yaw, pitch, look, fit: [1.86 * (1 - .12 * near), 1.4 * (1 - .12 * near) / (1 - top)], shift: [0, -top], reach: 2.1, bounce: [.8, .82, .8], lamp: [...(spot ?? [0, 0]), lamp] });
    // The names step aside for each other, and stay inside.
    const { clientWidth: w, clientHeight: h } = canvas, put = parts.map((p) => { const [x, y] = shot.at(p.at[0], p.high * p.born + p.lift, p.at[1]); return { x: x * w, y: y * h, w: p.w / 2 + 2, h: p.h / 2 + 1 }; });
    for (let round = 0; round < 6; round++) for (let i = 0; i < 14; i++) for (let j = 0; j < i; j++) {
      const a = put[i], b = put[j], dx = a.x - b.x, dy = a.y - b.y, ox = a.w + b.w - Math.abs(dx), oy = a.h + b.h - Math.abs(dy); if (ox <= 0 || oy <= 0) continue;
      if (oy <= ox) { const m = oy / 2 * (dy < 0 ? -1 : 1); a.y += m; b.y -= m; } else { const m = ox / 2 * (dx < 0 ? -1 : 1); a.x += m; b.x -= m; }
    }
    parts.forEach((p, i) => { const o = put[i]; p.b.style.transform = `translate(-50%,-50%) translate(${Math.min(w - o.w, Math.max(o.w, o.x)).toFixed(1)}px,${o.y.toFixed(1)}px)`; });
    if (busy) ask();
  }
  let focus0 = [0, 0], spot0 = null;
  const under = (e) => {
    if (!shot) return null; const r = canvas.getBoundingClientRect(), u = (e.clientX - r.left) / r.width, v = (e.clientY - r.top) / r.height; mouse = [u, v];
    // Highest first: a raised block hides what is behind it. Damascus is tiny, so it is caught from a little further away.
    for (const p of [...parts].sort((a, b) => b.high + b.lift - a.high - a.lift)) { const g = shot.ground(u, v, p.high + p.lift); if (!g) continue; if (p.code === 'SY-DI' ? Math.hypot(g[0] - p.at[0], g[1] - p.at[1]) < .075 : rings[p.code].some((ring) => inside(g, ring))) return p.code; }
    return null;
  };
  canvas.addEventListener('pointermove', (e) => { if (drag) { turn = Math.max(-.7, Math.min(.7, drag.turn + (e.clientX - drag.x) * .004)); drag.moved ||= Math.abs(e.clientX - drag.x) > 6; } over = under(e); canvas.style.cursor = over ? 'pointer' : 'grab'; if (e.pointerType !== 'mouse') mouse = null; ask(); });
  canvas.addEventListener('pointerdown', (e) => { drag = { x: e.clientX, turn, moved: false }; over = under(e); if (e.pointerType !== 'mouse') mouse = null; ask(); });
  addEventListener('pointerup', (e) => { if (drag && !drag.moved && over && e.target === canvas) press(over); drag = null; });
  canvas.addEventListener('pointercancel', () => { drag = null; over = null; });
  box.addEventListener('pointerleave', () => { mouse = null; over = null; ask(); });
  canvas.addEventListener('picture', ask);
  const measure = () => { for (const p of parts) { p.w = p.b.offsetWidth; p.h = p.b.offsetHeight; } ask(); }; new ResizeObserver(measure).observe(canvas); document.fonts?.ready.then(measure);
  new IntersectionObserver(([e]) => {
    seen = e.isIntersecting; if (!seen) return;
    if (scene === null) { try { for (const c of CODES) addBlock(c, rings[c][0], BLOCK); scene = Scene(canvas); box.classList.add('live'); } catch { scene = undefined; flat(); } }
    ask();
  }, { rootMargin: '200px' }).observe(canvas);
  canvas.addEventListener('webglcontextlost', () => { box.classList.remove('live'); flat(); });
  // The same map without WebGL.
  function flat() {
    if (box.querySelector('svg')) return; const S = 'http://www.w3.org/2000/svg', svg = document.createElementNS(S, 'svg'); svg.setAttribute('viewBox', `0 0 ${SHEET.join(' ')}`);
    for (const p of [...parts].reverse()) { const e = document.createElementNS(S, 'path'); e.setAttribute('d', SHAPES[p.code][0]); e.setAttribute('fill', MOSAIC[p.i]); e.addEventListener('click', () => press(p.code)); svg.append(e); p.path = e; const [, x, y] = SHAPES[p.code]; Object.assign(p.b.style, { left: `${x / SHEET[0] * 100}%`, top: `${y / SHEET[1] * 100}%`, transform: 'translate(-50%,-50%)' }); }
    box.classList.add('flat'); box.prepend(svg);
  }
  return {
    set(next) {
      if (next.counts) counts = next.counts; if ('chosen' in next) chosen = next.chosen; const most = Math.max(1, ...Object.values(counts));
      for (const p of parts) { const n = counts[p.code] ?? 0; p.want = .1 + .3 * Math.sqrt(n / most) + (p.code === 'SY-DI' ? .06 : 0); p.b.firstChild.textContent = GOVS[p.i][document.documentElement.lang === 'ar' ? 1 : 2]; p.b.lastChild.textContent = n || ''; p.b.setAttribute('aria-pressed', p.code === chosen); p.b.setAttribute('aria-label', name(p.i, n)); p.path?.classList.toggle('on', p.code === chosen); }
      measure();
    },
  };
}
