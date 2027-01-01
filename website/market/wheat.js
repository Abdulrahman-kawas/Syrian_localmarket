// The field behind signing in: our own photograph, whose ears sway by a few pixels. No film to download: the graphics card moves the picture.
// Without WebGL, or with "reduce motion", the photograph simply stands still.
import { h } from './ui.js';

const SEE = 'attribute vec2 p; varying vec2 at; void main() { at = vec2(p.x + 1., 1. - p.y) / 2.; gl_Position = vec4(p, 0., 1.); }';
// Trees and ground hold still, the ears move most; a slow breath of wind crosses the field.
const SWAY = `precision mediump float; varying vec2 at; uniform sampler2D photo; uniform float t;
void main() { float free = smoothstep(.14, .36, at.y) * (1. - smoothstep(.5, 1., at.y)), wind = .6 + .4 * sin(t * .35 - at.x * 4.);
  float move = sin(t * 1.15 - at.x * 7. + at.y * 2.) + .35 * sin(t * 2.3 - at.x * 19. + at.y * 5.);
  gl_FragColor = texture2D(photo, vec2(at.x + .0085 * free * wind * move, at.y)); }`;

export function wheat() {
  const img = h('img', { src: 'story/wheat.webp', alt: '', width: 1024, height: 768 }), box = h('div.wheat', { 'aria-hidden': 'true' }, img);
  if (!matchMedia('(prefers-reduced-motion: reduce)').matches) img.decode().then(() => blow(box, img)).catch(() => { /* the photograph stands */ });
  return box;
}
function blow(box, img) {
  const c = h('canvas', { width: img.naturalWidth, height: img.naturalHeight }), g = c.getContext('webgl', { antialias: false, powerPreference: 'low-power' }); if (!g) return;
  const p = g.createProgram(); for (const [kind, text] of [[g.VERTEX_SHADER, SEE], [g.FRAGMENT_SHADER, SWAY]]) { const s = g.createShader(kind); g.shaderSource(s, text); g.compileShader(s); g.attachShader(p, s); }
  g.linkProgram(p); if (!g.getProgramParameter(p, g.LINK_STATUS)) return; g.useProgram(p);
  g.bindBuffer(g.ARRAY_BUFFER, g.createBuffer()); g.bufferData(g.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), g.STATIC_DRAW); g.enableVertexAttribArray(0); g.bindAttribLocation(p, 0, 'p');
  const place = g.getAttribLocation(p, 'p'); g.enableVertexAttribArray(place); g.vertexAttribPointer(place, 2, g.FLOAT, false, 0, 0);
  g.bindTexture(g.TEXTURE_2D, g.createTexture()); for (const [k, v] of [[g.TEXTURE_WRAP_S, g.CLAMP_TO_EDGE], [g.TEXTURE_WRAP_T, g.CLAMP_TO_EDGE], [g.TEXTURE_MIN_FILTER, g.LINEAR]]) g.texParameteri(g.TEXTURE_2D, k, v);
  g.texImage2D(g.TEXTURE_2D, 0, g.RGB, g.RGB, g.UNSIGNED_BYTE, img);
  const t = g.getUniformLocation(p, 't'); let last = 0;
  const draw = (now) => {  // 24 pictures a second are plenty for a breath of wind; a hidden page asks for none
    if (c.isConnected || !last) requestAnimationFrame(draw); else { g.getExtension('WEBGL_lose_context')?.loseContext(); return; }
    if (now - last < 40) return; last = now; g.uniform1f(t, now / 1000); g.drawArrays(g.TRIANGLE_STRIP, 0, 4); if (!c.isConnected) box.append(c);
  };
  c.addEventListener('webglcontextlost', () => c.remove()); requestAnimationFrame(draw);
}
