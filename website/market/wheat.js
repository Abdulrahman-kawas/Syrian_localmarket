// The field behind signing in: a real film of ears in the wind, silent. Two copies of it take turns and melt into one another, so that
// nobody sees where it begins again. It starts once all of it is here and the ornament is drawn: a slow connection cannot make it stop and go.
// With "reduce motion", with data saving, or where the film cannot play, its first picture stands still.
import { h } from './ui.js';

const MELT = 1, DRAWN = 2600;
export function wheat() {
  const box = h('div.wheat', { 'aria-hidden': 'true' }, h('img', { src: 'story/field.webp', alt: '', width: 1280, height: 720 })), since = performance.now();
  if (matchMedia('(prefers-reduced-motion: reduce)').matches || navigator.connection?.saveData) return box;
  (async () => {
    const r = await fetch(`story/field${innerWidth * Math.min(devicePixelRatio, 2) > 1000 && innerWidth > 700 ? '' : '-small'}.mp4`); if (!r.ok) return;
    const src = URL.createObjectURL(new Blob([await r.arrayBuffer()], { type: 'video/mp4' }));
    const films = [0, 1].map(() => { const film = h('video', { src, width: 1280, height: 720, preload: 'auto', tabindex: '-1', disablepictureinpicture: '' }); film.muted = film.playsInline = true; return film; });  // phones play by themselves only what is silent and stays in the page
    await new Promise((f) => setTimeout(f, DRAWN - (performance.now() - since))); if (!box.isConnected) return URL.revokeObjectURL(src);
    box.append(...films); const [under, over] = films;
    // The lower one is always there; the upper one comes and goes above it.
    const turn = (film, next) => film.addEventListener('timeupdate', () => { if (film.duration - film.currentTime > MELT + .5 || !next.paused) return; next.play().then(() => over.classList.toggle('on', next === over)).catch(() => {}); });
    turn(under, over); turn(over, under); for (const film of films) film.addEventListener('ended', () => { film.currentTime = 0; });
    under.addEventListener('playing', () => under.classList.add('on'), { once: true }); await under.play();
  })().catch(() => { /* the picture stands */ });
  return box;
}
