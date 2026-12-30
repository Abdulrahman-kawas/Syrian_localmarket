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

  // Day and night: two looks of the same page. Without a choice the device decides.
  const dark = matchMedia('(prefers-color-scheme: dark)'), SUN = '<circle cx="12" cy="12" r="4.4"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3M4.9 4.9l2.1 2.1M17 17l2.1 2.1M4.9 19.1L7 17M17 7l2.1-2.1"/>', MOON = '<path d="M20 14.2A8.4 8.4 0 0 1 9.8 4a8.4 8.4 0 1 0 10.2 10.2z"/>';
  window.isNight = () => root.dataset.theme ? root.dataset.theme === 'dark' : dark.matches;
  window.showMode = () => {
    const night = isNight(), b = document.getElementById('mode'), ar = root.lang === 'ar'; document.querySelector('meta[name=theme-color]').content = night ? '#07352B' : '#EAF5ED'; if (!b) return;
    b.innerHTML = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${night ? SUN : MOON}</svg>`; b.setAttribute('aria-label', night ? (ar ? 'وضع نهاري' : 'Day look') : (ar ? 'وضع ليلي' : 'Night look')); b.title = b.getAttribute('aria-label');
  };
  document.getElementById('mode')?.addEventListener('click', () => spread(() => { const to = isNight() ? 'light' : 'dark'; root.dataset.theme = to; try { localStorage.setItem('theme', to); } catch { /* only for this visit */ } showMode(); dispatchEvent(new Event('theme')); }));
  dark.addEventListener('change', () => { showMode(); dispatchEvent(new Event('theme')); });
  const top = document.querySelector('.top'), low = () => top?.classList.toggle('on', scrollY > 24); addEventListener('scroll', low, { passive: true }); low();
}
