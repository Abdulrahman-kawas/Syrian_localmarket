// The field behind signing in: a real film of ears in the wind, silent, nine seconds that close into a ring.
// With "reduce motion", with data saving, or where the film cannot play, its first picture stands still.
import { h } from './ui.js';

export function wheat() {
  const box = h('div.wheat', { 'aria-hidden': 'true' }, h('img', { src: 'story/field.webp', alt: '', width: 1280, height: 720 }));
  if (matchMedia('(prefers-reduced-motion: reduce)').matches || navigator.connection?.saveData) return box;
  const film = h('video', { src: `story/field${innerWidth * Math.min(devicePixelRatio, 2) > 1000 && innerWidth > 700 ? '' : '-small'}.mp4`, width: 1280, height: 720, preload: 'auto', tabindex: '-1', disablepictureinpicture: '' });
  film.muted = film.loop = film.playsInline = true;  // phones play by themselves only what is silent and stays in the page
  film.addEventListener('playing', () => film.classList.add('on'), { once: true });
  box.append(film); film.play().catch(() => { /* the picture stands */ });
  return box;
}
