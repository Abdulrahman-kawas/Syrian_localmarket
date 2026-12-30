// The models put together: a tray that empties, a loaf that tears, a carton that opens, a sack of feed.
{
const { move, size, turnX, turnY, turnZ, chain } = M3, tau = Math.PI * 2;
const ease = (x) => { x = Math.min(1, Math.max(0, x)); return x * x * (3 - 2 * x); };
const rand = (i) => { const x = Math.sin(i * 127.1 + 3.7) * 43758.5453; return x - Math.floor(x); };
const pieces = [];
for (let i = 0; i < 18; i++) pieces.push({ m: ['baklava'], r: .8, a: i / 18 * tau, turn: 0 });
for (let i = 0; i < 11; i++) pieces.push({ m: ['nest', 'nuts'], r: .475, a: (i + .5) / 11 * tau, turn: rand(i) * tau });
for (let i = 0; i < 4; i++) pieces.push({ m: ['maamoul'], r: .175, a: (i + .25) / 4 * tau, turn: rand(i + 40) * tau });
// The order in which people take them.
const order = pieces.map((_, i) => i).sort((a, b) => rand(a + 9) - rand(b + 9)), turnOf = []; order.forEach((p, k) => { turnOf[p] = k; });
const box = (y0, tint) => { const s = 1.24, d = .86, h = .62, p = (at) => ({ mesh: 'panel', at, kind: 4, tint }); return [
  p(chain(move(0, y0 + .005, 0), size(s, 1, d))),
  p(chain(move(0, y0 + h / 2, d / 2), turnX(tau / 4), size(s, 1, h))), p(chain(move(0, y0 + h / 2, -d / 2), turnX(tau / 4), size(s, 1, h))),
  p(chain(move(s / 2, y0 + h / 2, 0), turnZ(tau / 4), size(h, 1, d))), p(chain(move(-s / 2, y0 + h / 2, 0), turnZ(tau / 4), size(h, 1, d)))]; };
window.Things = {
  pieces: pieces.length,
  // gone: how many pieces were taken; a fraction is one on its way.
  tray(share) {
    const gone = share * pieces.length, items = [{ mesh: 'tray', at: move(0, 0, 0), kind: 2 }];
    pieces.forEach((q, i) => {
      const t = Math.min(1, Math.max(0, gone - turnOf[i])); if (t >= 1) return;
      const k = ease(t), s = 1.02 * (1 - ease((t - .45) / .55)) * (.97 + .06 * rand(i + 70));
      const at = chain(move(q.r * Math.cos(q.a), k * .75, -q.r * Math.sin(q.a)), turnY(q.a + (rand(i + 20) - .5) * .12), turnZ(k * .5), size(Math.max(s, .001)), turnY(q.turn));
      for (const m of q.m) items.push({ mesh: m, at });
    });
    return items;
  },
  bread(t) {
    const k = ease(t), items = [];
    for (const [side, d] of [['breadL', -1], ['breadR', 1]]) { const at = chain(move(d * .3 * k, .05 + .14 * k, 0), turnZ(-d * .2 * k), turnY(-d * .1 * k)); for (const part of ['top', 'base', 'crumb']) items.push({ mesh: side + part, at }); }
    return items;
  },
  carton(open, tint) {
    const o = ease(open), s = 1.24, d = .86, h = .62, items = box(0, tint);
    const flap = (z) => ({ mesh: 'panel', kind: 4, tint, at: chain(move(0, h, z * d / 2), turnX(z * (tau / 2 * .72 * o)), move(0, 0, -z * d / 4), size(s, 1, d / 2)) });
    const side = (x) => ({ mesh: 'panel', kind: 4, tint, at: chain(move(x * s / 2, h - .004, 0), turnZ(-x * (tau / 2 * .7 * o)), move(-x * d / 4, 0, 0), size(d / 2, 1, d)) });
    items.push(side(-1), side(1), flap(-1), flap(1));
    if (o > .02) for (let i = 0; i < 3; i++) for (let j = 0; j < 2; j++) items.push({ mesh: 'can', at: chain(move((i - 1) * .405, .01, (j - .5) * .415), turnY(rand(i * 2 + j) * .5 - .25), size(.97)) });
    return items;
  },
  // An Awassi sheep at a tub. low: 0 head up, 1 head in the tub. food: how full the tub is.
  sheep(low = 1, food = 1) {
    const all = ['wool', 'chest', 'rump'].map((mesh) => ({ mesh, at: move(0, 0, 0) }));
    for (const [x, z, a] of [[-.38, .2, .06], [-.4, -.2, -.05], [.4, .19, -.05], [.36, -.19, .06]]) all.push({ mesh: 'leg', at: chain(move(x, 0, z), turnZ(a)) });
    const k = ease(low), neck = chain(move(.74 + .06 * k, 1.12 - .27 * k, 0), turnZ(.12 - 1.0 * k)), eye = (d) => ({ mesh: 'bead', at: chain(neck, move(.12, .045, d * .108)) });
    all.push(...['face', 'neck'].map((mesh) => ({ mesh, at: neck })), eye(1), eye(-1));
    for (const d of [1, -1]) all.push({ mesh: 'ear', at: chain(neck, move(-.0, .06, d * .1), turnZ(1.0 * k + .15), turnX(-d * .75), size(1, 1, d)) });
    all.push({ mesh: 'tub', at: move(1.22, 0, 0) });
    if (food > .01) for (let i = 0; i < 26; i++) { const r = .36 * Math.sqrt(rand(i)), a = rand(i + 30) * tau; all.push({ mesh: 'crust', at: chain(move(1.22 + r * Math.cos(a), .1 + (.05 + .13 * (1 - r / .4) * rand(i + 60) + .05) * food, r * Math.sin(a)), turnY(rand(i + 90) * tau), turnZ((rand(i + 120) - .5) * .9), size(.62 + .35 * rand(i + 150))) }); }
    return all;
  },
  wrap: () => ['roll', 'filling', 'paper'].map((mesh) => ({ mesh, at: chain(turnY(-1.02), turnZ(.05)) })),
  sack: () => [{ mesh: 'sack', kind: 3, at: move(0, 0, 0) }, { mesh: 'cord', at: move(0, 0, 0) }],
  cans: () => [[-.24, .1, .1], [.24, .1, -.25], [0, -.28, 0]].map(([x, z, a]) => ({ mesh: 'can', at: chain(move(x, 0, z), turnY(a - Math.PI / 2)) })),
  bowl: () => [{ mesh: 'bowl', at: move(0, 0, 0) }, { mesh: 'labneh', at: move(0, 0, 0) }],
  meat: () => [{ mesh: 'board', at: move(0, 0, 0) }, ...[[-.42, .02, .08, .15, .02], [.02, -.06, .1, -.35, .1], [.45, .06, .1, .3, .14]].map(([x, z, y, a, tilt]) => ({ mesh: 'steak', at: chain(move(x, y, z), turnZ(tilt), turnY(a), size(.95)) }))],
  dish: () => [{ mesh: 'dish', at: move(0, 0, 0) }, { mesh: 'mujaddara', at: move(0, 0, 0) }],
  okra() {
    const items = [{ mesh: 'dish', at: move(0, 0, 0) }, { mesh: 'stew', at: move(0, 0, 0) }];
    for (let i = 0, n = 0; n < 15 && i < 60; i++) { const x = .06 + .52 * rand(i), z = (rand(i + 200) - .5) * 1.1; if (Math.hypot(x, z) > .58) continue; items.push({ mesh: 'pod', at: chain(move(x, .15 + .05 * rand(i + 90) + .05 * (1 - Math.hypot(x, z)), z), turnY(rand(i + 400) * tau), turnZ((rand(i + 300) - .5) * .5), size(.92)) }); n++; }
    return items;
  },
  // Nine small things that go with the handover number, in the order of the app's pictures.
  charms: [
    () => [{ mesh: 'stalk', at: move(0, 0, 0) }, ...[0, 1, 2, 3, 4].flatMap((i) => [-1, 1].map((d) => ({ mesh: 'grain', at: chain(move(-.02 + d * .03, .36 + i * .155, d * .03), turnZ(-d * (.62 - i * .05)), size(1.12)) }))), { mesh: 'grain', at: chain(move(0, 1.08, 0), size(1.2)) }],
    () => [{ mesh: 'loaf', at: chain(turnY(.5), turnZ(.06)) }],
    () => [...['fish', 'tail', 'fin'].map((mesh) => ({ mesh, at: move(0, 0, 0) })), ...[1, -1].map((d) => ({ mesh: 'eye', at: chain(move(-.6, .47, d * .088), turnY(d > 0 ? -.2 : tau / 2 + .2)) }))],
    () => ['tomato', 'calyx', 'stem'].map((mesh) => ({ mesh, at: turnZ(-.1) })),
    () => [{ mesh: 'aubergine', at: move(0, 0, 0) }, ...['cap', 'nub'].map((mesh) => ({ mesh, at: chain(move(.17, .985, 0), turnZ(-.3), size(1.2)) }))],
    () => [{ mesh: 'cherry', at: chain(move(-.3, 0, 0), turnZ(.08)) }, { mesh: 'cherry', at: chain(move(.3, -.03, .06), turnY(1), turnZ(-.06), size(.96)) }, { mesh: 'stemL', at: move(0, 0, 0) }, { mesh: 'stemR', at: move(0, 0, 0) }, { mesh: 'leaf', at: chain(move(.16, 1.2, 0), turnZ(-.25), turnX(.5), size(1.05)) }],
    () => [{ mesh: 'pot', at: move(0, 0, 0) }, { mesh: 'soup', at: move(0, 0, 0) }],
    () => [{ mesh: 'twig', at: move(0, 0, 0) }, ...[[-.25, .3, 2.1, .2], [.05, .52, -.35, -.3], [.3, .74, 2.0, .3], [.58, 1, .4, .1]].map(([x, y, a, t]) => ({ mesh: 'leaf', at: chain(move(x, y, 0), turnZ(a), turnX(t + .9), size(.9, .9, .8)) })), { mesh: 'olive', at: chain(move(.02, .16, .1), turnZ(.15), size(1.05)) }, { mesh: 'olive', at: chain(move(.46, .5, .1), turnZ(-.12), size(1.05)) }],
    () => ['bottle', 'lid'].map((mesh) => ({ mesh, at: move(0, 0, 0) })),
  ],
  tomatoes: () => [[-.42, .1, 0, 1], [.44, .06, 1, .95], [.02, .5, 2, .9], [.0, -.42, 3, .98]].flatMap(([x, z, a, s]) => ['tomato', 'calyx', 'stem'].map((mesh) => ({ mesh, at: chain(move(x, 0, z), turnZ((a - 1.5) * .12), turnY(a), size(s)) }))),
};
}
