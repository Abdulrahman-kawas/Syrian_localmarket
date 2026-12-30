// One table for the whole app: food around it, one offer close up, the picture of the number, and who gave to whom.
// Uses scene.js and things.js of the website and sufra-models.js. It draws only while something moves.
{
const { move, size, turnY, turnZ, chain } = M3, tau = Math.PI * 2, RING = 1.62, TABLE = 2.55;
const ease = (x) => { x = Math.min(1, Math.max(0, x)); return x * x * (3 - 2 * x); };
const pop = (x) => { x = Math.min(1, Math.max(0, x)); return x === 1 ? 1 : 1 - Math.pow(1 - x, 3) * Math.cos(x * 5); };
const lerp = (a, b, k) => a + (b - a) * k, blend = (a, b, k) => a.map((x, i) => lerp(x, b[i], k));
const rgb = (c) => [1, 3, 5].map((i) => parseInt(c.slice(i, i + 2), 16) / 255);
// The food, in the order of the offers, and the size that makes them equals on the table.
const FOOD = [[() => Things.bowl(), .7], [() => Things.dish(), .64], [() => Things.bread(0), .58], [() => Things.tomatoes(), .68], [() => Things.tray(0), .52], [() => Things.okra(), .64], [() => Things.cans(), 1.1]];
const PLACES = [[], [[0, 0, 1]], [[-.52, 0, .72], [.52, 0, .72]], [[-.55, -.34, .64], [.55, -.34, .64], [0, .5, .64]], [[-.52, -.42, .6], [.52, -.42, .6], [-.52, .52, .6], [.52, .52, .6]]];

window.Sufra = function (canvas, { onPick, onTap }) {
  const scene = Scene(canvas, true), still = matchMedia('(prefers-reduced-motion: reduce)'), made = {};
  const food = (i) => made[i] ??= FOOD[i][0](), S = { screen: 'home', list: [0], sel: 0, fold: 8, tint: [.12, .3, .6], inlay: [.6, .8, .75], bounce: [.8, .8, .85], qty: 1 };
  let zoom = 0, pos = 0, goal = 0, near = 0, spin = 0, turn = 0, enter = 0, qty = 1, last = 0, frame = 0, held = null;
  const n = () => S.list.length, at = (p) => ((Math.round(p) % n()) + n()) % n();
  const put = (out, items, m) => { for (const it of items) out.push({ ...it, at: chain(m, it.at) }); };
  const table = (m) => ({ mesh: 'table', kind: 5, at: m, tint: S.tint, inlay: S.inlay, fold: S.fold });

  function draw() {
    const items = [], base = { bounce: S.bounce, floor: null };
    if (S.screen === 'show') {
      const k = pop(enter);
      items.push(table(chain(turnY(enter * .9), size(1.0)))); put(items, Things.charms[8](), chain(turnY(turn + spin - .25), size(.92 * Math.max(.001, k))));
      return scene.draw({ ...base, items, pitch: .34, distance: 5.4, look: [0, .42, 0], reach: 1.5, shift: [0, .02] });
    }
    if (S.screen === 'done') {
      const t = ease((enter - .25) / .6), x = lerp(1.02, -1.02, t), y = Math.sin(t * Math.PI) * .75;
      for (const d of [1, -1]) items.push(table(chain(move(d * 1.02, 0, 0), size(.86))));
      put(items, food(S.list[near]), chain(move(x, y, 0), turnY(turn + t * tau), turnZ(Math.sin(t * tau) * .12), size(FOOD[S.list[near]][1] * .98)));
      return scene.draw({ ...base, items, pitch: .5, distance: 6.4, look: [0, .34, 0], reach: 2.2 });
    }
    const z = ease(zoom), step = tau / n(), open = ease(enter);
    items.push(table(chain(turnY(pos * step - (1 - open) * 1.4), size(TABLE))));
    S.list.forEach((i, k) => {
      let a = (pos - k) * step; a -= Math.round(a / tau) * tau;
      const front = Math.max(0, 1 - Math.abs(a) / Math.min(step, 1.2)), mine = k === at(pos), s = FOOD[i][1] * (1 + .2 * front) * pop(enter * 2.2 - k * .16) * (mine ? 1 : 1 - z);
      if (s < .004) return;
      const spot = chain(turnY(a - (1 - open) * 1.4), move(0, 0, RING));
      if (mine && z > 0) for (let q = 0; q < Math.ceil(Math.max(1, qty)); q++) {
        const now = Math.max(1, Math.floor(qty)), f = qty - now, from = PLACES[now], to = PLACES[Math.min(4, now + (f > 0 ? 1 : 0))], here = from[q] ?? to[q], there = to[q] ?? here, g = ease(f), e = q < now ? 1 : g;
        put(items, food(i), chain(spot, move(lerp(here[0], there[0], g) * z, 0, lerp(here[1], there[1], g) * z), turnY((turn + spin) * z), size(Math.max(.001, s * e * lerp(1, lerp(here[2], there[2], g), z)))));
      } else put(items, food(i), chain(spot, size(s)));
    });
    const far = { pitch: .5, distance: 5.35, look: [0, .1, .62], shift: [0, .0] }, close = { pitch: .66, distance: 4.0, look: [0, .12, RING], shift: [0, -.02] };
    scene.draw({ ...base, items, pitch: lerp(far.pitch, close.pitch, z), distance: lerp(far.distance, close.distance, z), look: blend(far.look, close.look, z), shift: blend(far.shift, close.shift, z), reach: 2.7 });
  }
  function tick(now) {
    frame = 0; const dt = Math.min(.05, (now - last) / 1000 || .016); last = now; let busy = false;
    const go = (v, to, speed) => { const d = to - v; if (still.matches || Math.abs(d) < .0008) return to; busy = true; return v + d * (1 - Math.exp(-dt * speed)); };
    if (!held) pos = go(pos, goal, 9);
    zoom = go(zoom, S.screen === 'detail' ? 1 : 0, 8); qty = go(qty, S.qty, 10); spin = held ? spin : go(spin, 0, 2.2);
    const long = S.screen === 'done' ? 2.2 : S.screen === 'show' ? .8 : 1.3;
    if (enter < 1) { enter = still.matches ? 1 : Math.min(1, enter + dt / long); busy = true; }
    if (!scene.lost()) draw();
    if (busy) wake();
  }
  const wake = () => { if (!frame) frame = requestAnimationFrame(tick); };
  const seek = (k) => { const step = n(); let d = k - at(goal); if (d > step / 2) d -= step; if (d < -step / 2) d += step; goal = Math.round(goal) + d; };

  // A finger turns the table; up and down stays with the page.
  const down = (e) => { if (e.target.closest('button,a,input') || !'home detail show'.includes(S.screen)) return; const r = canvas.getBoundingClientRect(); if (e.clientY > r.bottom - 10) return; held = { x: e.clientX, x0: e.clientX, t: e.timeStamp, v: 0, k: canvas.offsetWidth / r.width || 1, left: r.left, id: e.pointerId }; };
  const drag = (e) => {
    if (!held || e.pointerId !== held.id) return; const dx = (e.clientX - held.x) * held.k; if (!dx) return;
    held.v = dx / Math.max(1, e.timeStamp - held.t); held.x = e.clientX; held.t = e.timeStamp;
    if (S.screen === 'home') { pos += dx / 170; goal = pos; const k = at(pos); if (k !== near) { near = k; onPick(S.list[k]); } } else spin += dx / 90;
    wake();
  };
  const up = (e) => {
    if (!held || e.pointerId !== held.id) return; const h = held, moved = Math.abs(e.clientX - h.x0) * h.k; held = null;
    if (S.screen === 'home') {
      if (e.type === 'pointerup' && moved < 7) { const x = (e.clientX - h.left) * h.k / canvas.offsetWidth; if (x > .3 && x < .7) onTap(); else step(x < .3 ? 1 : -1); return; }
      goal = Math.round(pos + Math.max(-1.4, Math.min(1.4, h.v * 1.1))); const k = at(goal); if (k !== near) { near = k; onPick(S.list[k]); }
    }
    wake();
  };
  const step = (d) => { goal = Math.round(goal) + d; near = at(goal); onPick(S.list[near]); wake(); };
  let zone = null; const size1 = new ResizeObserver(wake); size1.observe(canvas);
  const hear = (el, on) => { const f = on ? 'addEventListener' : 'removeEventListener'; el[f]('pointerdown', down); window[f]('pointermove', drag); window[f]('pointerup', up); window[f]('pointercancel', up); };
  still.addEventListener('change', wake);
  return {
    set({ tint, inlay, ground, ...o }) {
      const was = S.screen, count = S.list.join(); Object.assign(S, o); S.tint = rgb(tint); S.inlay = rgb(inlay); S.bounce = blend(rgb(ground), rgb(tint), .35);
      if (S.list.join() !== count) { near = Math.max(0, S.list.indexOf(S.sel)); pos = goal = near; }
      else if (S.list[near] !== S.sel && S.list.includes(S.sel)) { near = S.list.indexOf(S.sel); seek(near); if (S.screen !== 'home') pos = goal; }
      if (S.screen !== was) { spin = 0; if (S.screen === 'show' || S.screen === 'done' || was === 'show' || was === 'done') enter = S.screen === 'detail' ? 1 : 0; if (S.screen === 'detail' && was !== 'home') zoom = 1; if (S.screen === 'home' && was !== 'detail') zoom = 0; }
      wake();
    },
    step, wake, listen(el) { if (zone === el) return; if (zone) hear(zone, false); zone = el; if (el) hear(el, true); },
    stop() { cancelAnimationFrame(frame); if (zone) hear(zone, false); size1.disconnect(); still.removeEventListener('change', wake); },
  };
};
}
