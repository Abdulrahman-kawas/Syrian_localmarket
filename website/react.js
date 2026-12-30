// How the pages answer to the mouse and to a press. No library: one listener, one frame, only what is under the pointer.
//   .lit     a light follows the pointer over it
//   .lean    it leans towards the pointer in 3D
//   .pull    it comes a little towards the pointer
// Every press spreads the craft pattern of the governorate from the spot that was pressed.
{
  const calm = matchMedia('(prefers-reduced-motion: reduce)'), fine = matchMedia('(hover: hover) and (pointer: fine)'), root = document.documentElement;
  let now = null, x = 0, y = 0, asked = false;
  const rest = (e) => { e.style.setProperty('--rx', '0deg'); e.style.setProperty('--ry', '0deg'); e.style.setProperty('--px', '0px'); e.style.setProperty('--py', '0px'); };
  const frame = () => {
    asked = false; if (!now?.isConnected) return; const r = now.getBoundingClientRect(), u = (x - r.left) / r.width, v = (y - r.top) / r.height, s = now.style;
    s.setProperty('--mx', `${(u * 100).toFixed(1)}%`); s.setProperty('--my', `${(v * 100).toFixed(1)}%`);
    if (now.classList.contains('lean')) { s.setProperty('--ry', `${((u - .5) * 9).toFixed(2)}deg`); s.setProperty('--rx', `${((.5 - v) * 9).toFixed(2)}deg`); }
    if (now.classList.contains('pull')) { s.setProperty('--px', `${((u - .5) * 12).toFixed(1)}px`); s.setProperty('--py', `${((v - .5) * 8).toFixed(1)}px`); }
  };
  addEventListener('pointermove', (e) => {
    if (calm.matches || !fine.matches || e.pointerType !== 'mouse') return;
    const to = e.target.closest?.('.lit, .lean, .pull') ?? null; if (to !== now) { if (now) rest(now); now = to; }
    x = e.clientX; y = e.clientY; if (now && !asked) { asked = true; requestAnimationFrame(frame); }
  }, { passive: true });
  root.addEventListener('pointerleave', () => { if (now) rest(now); now = null; });
  addEventListener('pointerdown', (e) => {
    const to = e.target.closest?.('button, .btn, .lit, .press'); if (!to || calm.matches || to.disabled || to.closest('.names, .quiet')) return;
    const r = to.getBoundingClientRect(), w = document.createElement('i'), far = Math.hypot(Math.max(e.clientX - r.left, r.right - e.clientX), Math.max(e.clientY - r.top, r.bottom - e.clientY));
    w.className = 'wave'; w.style.cssText = `--x:${e.clientX - r.left}px;--y:${e.clientY - r.top}px;--far:${far}px`; w.setAttribute('aria-hidden', 'true');
    if (getComputedStyle(to).position === 'static') to.style.position = 'relative'; to.append(w); w.addEventListener('animationend', () => w.remove()); setTimeout(() => w.remove(), 1200);
  }, { passive: true });

  // The page changes its colours in a circle that opens from the spot that was pressed.
  let spot = [innerWidth / 2, 80]; addEventListener('pointerdown', (e) => { spot = [e.clientX, e.clientY]; }, { passive: true, capture: true });
  window.spread = (change) => {
    if (calm.matches || !document.startViewTransition || document.visibilityState !== 'visible') { change(); return; }
    const [a, b] = spot, far = Math.hypot(Math.max(a, innerWidth - a), Math.max(b, innerHeight - b)); root.classList.add('spread');
    const t = document.startViewTransition(change); t.ready.then(() => root.animate({ clipPath: [`circle(0 at ${a}px ${b}px)`, `circle(${far}px at ${a}px ${b}px)`] }, { duration: 620, easing: 'cubic-bezier(.3,.7,.2,1)', pseudoElement: '::view-transition-new(root)' })).catch(() => {}); t.finished.finally(() => root.classList.remove('spread'));
  };
}
