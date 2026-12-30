// The ornament as a pierced wall: its lines are cut through, and behind them a soft light wanders slowly and breathes.
// One light, one colour, very faint: words and food come first. Nothing shines, no coloured panes. The mouse lifts the light
// by a breath. Drawn by the graphics chip in one step, only while it is on screen; a weak device gets fewer dots, and with
// "reduce motion" the light stands still. The ornament is worked out from the few lines below: nothing to download.
//   Light(canvas, { quiet, always })   quiet: () => elements with words, where the light steps back; always: 'deep' for a dark ground
{
  const VERT = '#version 300 es\nin vec2 a; void main(){ gl_Position=vec4(a,0.,1.); }';
  // Step one, once: an eight-fold rosette and the star between four of them, as distance to the nearest line (r) and its direction (g, b).
  const TILE = `#version 300 es
precision highp float; out vec4 o; const float H=.3926991, K=.7853982;
const vec2 M=vec2(.5,0.), E=vec2(.3696,.1531), G=vec2(.419,.0949), T=vec2(.190,0.), S=vec2(.0952,.0394), D=vec2(.35355), X=vec2(.5,.342);
float seg(vec2 p, vec2 a, vec2 b){ vec2 q=p-a, d=b-a; return length(q-d*clamp(dot(q,d)/dot(d,d),0.,1.)); }
float look(vec2 p){
  p=fract(p+.5)-.5; vec2 q=abs(p); if(q.y>q.x) q=q.yx;
  float r=length(q), w=atan(q.y,q.x); w=w>H?K-w:w; vec2 v=r*vec2(cos(w),sin(w));
  vec2 c=.5-q; float s=length(c), z=atan(min(c.x,c.y),max(c.x,c.y)); z=z>H?K-z:z; vec2 u=s*vec2(cos(z),sin(z));
  return min(min(seg(v,M,E),seg(v,G,T)),min(seg(v,T,S),min(seg(q,D,X),min(seg(u,vec2(.158,0.),vec2(.1117,.0463)),seg(q,D,vec2(.3883))))));
}
void main(){ vec2 p=gl_FragCoord.xy/512.-.5; const float e=.002;
  o=vec4(min(look(p)/.12,1.),vec2(look(p+vec2(e,0.))-look(p-vec2(e,0.)),look(p+vec2(0.,e))-look(p-vec2(0.,e)))/(4.*e)+.5,1.); }`;
  // Step two, whenever the light moves.
  const WALL = `#version 300 es
precision highp float; out vec4 o; uniform sampler2D tile; uniform vec2 size, at; uniform float px, step1, power, time, inside, halo; uniform vec4 still[3]; uniform vec3 wall[2], hollow, lamp;
float strong(vec2 p){ float a=sin(p.x*.0052+time*.31+1.6*sin(p.y*.0043-time*.19)), b=sin(p.y*.0061-time*.27+1.4*sin(p.x*.0037+time*.23)); return smoothstep(-1.1,1.6,a+b*.8); }
float hash(vec2 p){ return fract(sin(dot(p,vec2(12.9898,78.233)))*43758.5453); }
void main(){
  vec2 p=vec2(gl_FragCoord.x,size.y*px-gl_FragCoord.y)/px; vec4 t=texture(tile,(p-vec2(size.x*.5,0.))/step1);
  float d=t.r*.12*step1, w=.0076*step1, a=.75/px; vec2 n=(t.gb-.5)*2.;
  vec3 c=mix(wall[0],wall[1],smoothstep(0.,1.15,length((p-size*vec2(.5,.35))/size)*1.25));
  float calm=1.; for(int i=0;i<3;i++){ vec2 e=abs(p-still[i].xy)-still[i].zw; calm=min(calm,smoothstep(-34.,46.,length(max(e,0.))+min(max(e.x,e.y),0.))); }
  float far=length(p-at), on=clamp(strong(p)+power*exp(-far*far/30000.)*.16,0.,1.)*mix(.35,1.,calm);
  float cut=1.-smoothstep(w-a,w+a,d);                                      // 1 in the slit
  c=mix(c,lamp,exp(-max(d-w,0.)*max(d-w,0.)/64.)*on*halo*(1.-cut));        // the light spills a little over the edge
  float deep=smoothstep(-.2,1.,dot(n,vec2(-.35,-.94))*d/w);                // the thickness of the wall shades the upper edge
  vec3 slit=mix(hollow,lamp,on*inside)*(1.-.10*deep);
  c=mix(c,slit,cut*mix(.45,1.,calm));
  o=vec4(c+(hash(gl_FragCoord.xy)-.5)/255.,1.);
}`;
  const rgb = (hex) => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255), calm = matchMedia('(prefers-reduced-motion: reduce)');
  const LOOK = {
    day: { wall: ['#E9F4EB', '#DBECE0'], hollow: '#D3E5D8', lamp: '#FFFBEA', inside: 1, halo: .42 },
    night: { wall: ['#0A3F33', '#05261F'], hollow: '#062B22', lamp: '#D9EFC4', inside: .3, halo: .05 },
    deep: { wall: ['#0B4A3C', '#06332A'], hollow: '#073329', lamp: '#D9EFC4', inside: .28, halo: .05 },
  };

  window.Light = (canvas, { quiet = () => [], always = '' } = {}) => {
    const box = canvas.parentElement, gl = canvas.getContext('webgl2', { alpha: false, antialias: false, depth: false, powerPreference: 'low-power' }); if (!gl) return;
    const make = (frag) => { const p = gl.createProgram(); for (const [k, s] of [[gl.VERTEX_SHADER, VERT], [gl.FRAGMENT_SHADER, frag]]) { const x = gl.createShader(k); gl.shaderSource(x, s); gl.compileShader(x); gl.attachShader(p, x); } gl.bindAttribLocation(p, 0, 'a'); gl.linkProgram(p); if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw Error([...gl.getAttachedShaders(p)].map((x) => gl.getShaderInfoLog(x)).join('\n')); return p; };
    let u, asked = false, seen = false, scale = 1, wrong = false, slow = 0, last = 0, time = Math.random() * 40, beat = 0;
    const to = { x: 0, y: 0, p: 0 }, is = { x: 0, y: 0, p: 0 };
    try {
      const tile = make(TILE), wall = make(WALL); gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW); gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
      const f = gl.createFramebuffer(), t = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, t); gl.texStorage2D(gl.TEXTURE_2D, 10, gl.RGBA8, 512, 512); gl.bindFramebuffer(gl.FRAMEBUFFER, f); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, t, 0);
      gl.viewport(0, 0, 512, 512); gl.useProgram(tile); gl.drawArrays(gl.TRIANGLES, 0, 3); gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.deleteFramebuffer(f); gl.generateMipmap(gl.TEXTURE_2D); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
      gl.useProgram(wall); u = Object.fromEntries(['size', 'px', 'step1', 'power', 'at', 'wall', 'hollow', 'lamp', 'inside', 'halo', 'still', 'time'].map((k) => [k, gl.getUniformLocation(wall, k)]));
    } catch (e) { console.warn(e.message); return; }

    const fit = () => {
      const w = canvas.clientWidth, h = canvas.clientHeight; if (!w || !h) return false;
      const px = Math.min(devicePixelRatio || 1, 1.75, Math.sqrt(2.4e6 / (w * h))) * scale, W = Math.round(w * px), H = Math.round(h * px);
      if (canvas.width !== W || canvas.height !== H) { canvas.width = W; canvas.height = H; gl.viewport(0, 0, W, H); }
      const l = LOOK[always || (isNight() ? 'night' : 'day')], c = canvas.getBoundingClientRect();
      gl.uniform2f(u.size, w, h); gl.uniform1f(u.px, W / w); gl.uniform1f(u.step1, w < 700 ? 170 : 236);
      gl.uniform3fv(u.wall, l.wall.flatMap(rgb)); gl.uniform3fv(u.hollow, rgb(l.hollow)); gl.uniform3fv(u.lamp, rgb(l.lamp)); gl.uniform1f(u.inside, l.inside); gl.uniform1f(u.halo, l.halo);
      const q = quiet().slice(0, 3).map((x) => x.getBoundingClientRect()).flatMap((x) => [x.left - c.left + x.width / 2, x.top - c.top + x.height / 2, x.width / 2, x.height / 2]); while (q.length < 12) q.push(-9e3, -9e3, 0, 0); gl.uniform4fv(u.still, q);
      return true;
    };
    function draw(now) {
      asked = false; if (!seen || gl.isContextLost()) return; const dt = Math.min(.12, (now - last) / 1000), run = now - last < 250; last = now;
      if (wrong) { wrong = !fit(); if (wrong) return; }
      const k = calm.matches ? 1 : 1 - Math.exp(-dt * 5), old = is.p; for (const x of ['x', 'y', 'p']) is[x] += (to[x] - is[x]) * k; if (old < .01 && to.p) { is.x = to.x; is.y = to.y; }
      gl.uniform2f(u.at, is.x, is.y); gl.uniform1f(u.power, is.p); if (run) time += dt; gl.uniform1f(u.time, time); gl.drawArrays(gl.TRIANGLES, 0, 3);
      if (run && dt < .25) { slow = slow * .9 + dt * 100; if (slow > 500 && scale > .45) { scale *= .75; slow = 0; wrong = true; } }  // a weak phone gets fewer dots, not fewer frames
      if (!calm.matches && !document.hidden) { clearTimeout(beat); beat = setTimeout(ask, 26); }
    }
    const ask = () => { if (!asked && seen) { asked = true; requestAnimationFrame(draw); } }, again = () => { wrong = true; ask(); };
    box.addEventListener('pointermove', (e) => { if (e.pointerType !== 'mouse') return; const r = canvas.getBoundingClientRect(); to.x = e.clientX - r.left; to.y = e.clientY - r.top; to.p = 1; ask(); }, { passive: true });
    box.addEventListener('pointerleave', () => { to.p = 0; ask(); });
    new IntersectionObserver(([e]) => { seen = e.isIntersecting; if (seen) { again(); canvas.classList.add('on'); } else clearTimeout(beat); }).observe(canvas);
    new ResizeObserver(again).observe(canvas); addEventListener('theme', again); document.addEventListener('visibilitychange', ask);
    canvas.addEventListener('webglcontextlost', () => canvas.classList.remove('on'));
  };
}
