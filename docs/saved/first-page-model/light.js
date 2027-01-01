// The ornament of the first screen, lighter on the phone than market/ornament.js, and the same to the eye.
// There the moving light shines through a mask, which has to be cut anew for every picture on the screen. Here the page's own colour lies on top as a finished tile with the lines cut out of it, and only the light below moves.
import { ornament as drawn } from '../../../website/market/ornament.js';

export function ornament() {
  const box = drawn(); box.classList.add('cut'); const veil = document.createElement('div'); veil.className = 'veil'; box.querySelector('.behind').after(veil); return box;
}
