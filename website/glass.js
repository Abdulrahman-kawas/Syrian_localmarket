// The ornament as a carved wall: the lines are slits, and behind them a light wanders slowly and changes its colour,
// light green, gold, a little turquoise and rose. Under the mouse it comes closer, and every few seconds a gleam runs over
// the wall as over glass. Drawn by the graphics chip in one step, 30 times a second and only while it is on screen; a weak
// device gets fewer dots, and with "reduce motion" the wall stands still. The ornament itself is not a picture but the few lines below, so there is nothing to download.
//   Glass(canvas, { arch, quiet })   arch: () => element in front of which a lit window stands; quiet: () => elements with words, where the wall steps back
{
  const VERT = '#version 300 es\nin vec2 a; void main(){ gl_Position=vec4(a,0.,1.); }';
  // Step one, once: an eight-fold rosette and the star between four of them, worked out as distances, into a small repeating picture.
  // r: distance to the nearest line, g: which pane, b and a: how the pane is tilted and where its edges are ground.
  const TILE = `#version 300 es
precision highp float; out vec4 o; const float H=.3926991, K=.7853982;
const vec2 M=vec2(.5,0.), E=vec2(.3696,.1531), G=vec2(.419,.0949), T=vec2(.190,0.), S=vec2(.0952,.0394), D=vec2(.35355), X=vec2(.5,.342);
float seg(vec2 p, vec2 a, vec2 b){ vec2 q=p-a, d=b-a; return length(q-d*clamp(dot(q,d)/dot(d,d),0.,1.)); }
float side(vec2 p, vec2 a, vec2 b){ vec2 d=b-a, q=p-a; return d.x*q.y-d.y*q.x; }
vec2 look(vec2 p){
  p=fract(p+.5)-.5; vec2 q=abs(p); if(q.y>q.x) q=q.yx;
  float r=length(q), w=atan(q.y,q.x); w=w>H?K-w:w; vec2 v=r*vec2(cos(w),sin(w));
  vec2 c=.5-q; float s=length(c), z=atan(min(c.x,c.y),max(c.x,c.y)); z=z>H?K-z:z; vec2 u=s*vec2(cos(z),sin(z)); const vec2 A=vec2(.158,0.), B=vec2(.1117,.0463);
  float d=min(min(seg(v,M,E),seg(v,G,T)),min(seg(v,T,S),min(seg(q,D,X),min(seg(u,A,B),seg(q,D,vec2(.3883))))));
  float id; if(side(v,M,E)>0.) id=side(v,T,S)>0.?0.:side(v,G,T)<0.?1.:2.; else id=side(q,D,X)<0.?3.:side(u,A,B)>0.?5.:4.;
  return vec2(d,id);
}
void main(){
  vec2 p=gl_FragCoord.xy/512.-.5; vec2 m=look(p); const float e=.002, W=.0105;
  vec2 g=vec2(look(p+vec2(e,0.)).x-look(p-vec2(e,0.)).x, look(p+vec2(0.,e)).x-look(p-vec2(0.,e)).x)/(2.*e);
  float a=atan(p.y,p.x); vec2 f=abs(p), t=vec2(0.);
  if(m.y==1.){ a=(floor(a/K)+.5)*K; t=vec2(cos(a),sin(a)); } else if(m.y==2.){ a=floor(a/K+.5)*K; t=-vec2(cos(a),sin(a)); }
  else if(m.y==3.) t=f.x>f.y?vec2(0.,sign(p.y)):vec2(sign(p.x),0.);
  else if(m.y==4.){ vec2 c=p-sign(p)*.5; a=(floor(atan(c.y,c.x)/K)+.5)*K; t=.7*vec2(cos(a),sin(a)); }
  vec2 n=m.x<W?g*(m.x/W):t*.45-g*.55*(1.-smoothstep(W,W+.028,m.x));
  o=vec4(min(m.x/.12,1.),(m.y+.5)/8.,n*.5+.5);
}`;
  // Step two, whenever something moves.
  const WALL = `#version 300 es
precision highp float; out vec4 o; uniform sampler2D tile; uniform vec2 size; uniform float px, step1, power, gleam, night, eve, time; uniform vec2 at; uniform vec4 arch, still[3];
uniform vec3 wall[2], line, glow, pane[6], light[4]; uniform float ink;
// What shines behind the slits: how strong here and now, and in which colour.
float strong(vec2 p){ float a=sin(p.x*.0052+time*.31+1.6*sin(p.y*.0043-time*.19)), b=sin(p.y*.0061-time*.27+1.4*sin(p.x*.0037+time*.23)); return smoothstep(-.55,1.5,a+b*.8); }
vec3 shade(vec2 p){ float a=.5+.5*sin(p.x*.0033-time*.21+1.3*sin(p.y*.0029+time*.13)), b=.5+.5*sin((p.x+p.y)*.0026+time*.17+2.); return mix(mix(light[0],light[1],smoothstep(.25,.8,a)),mix(light[2],light[3],a),smoothstep(.62,.95,b)*.75); }
struct Glas { float strap; float id; vec2 n; float edge; float d; };
Glas glas(vec2 p, float s, float w){ vec4 t=texture(tile,p/s); float d=t.r*.12, a=.75/(px*s)+.0012; return Glas(1.-smoothstep(w-a,w+a,d), floor(t.g*8.), t.ba*2.-1., smoothstep(w,w+.05,d), d); }
float hash(vec2 p){ return fract(sin(dot(p,vec2(12.9898,78.233)))*43758.5453); }
void main(){
  vec2 p=vec2(gl_FragCoord.x,size.y*px-gl_FragCoord.y)/px; const vec2 run=vec2(.8,.6);
  float span=dot(size,run), far=length(p-at), m=power*exp(-far*far/42000.);
  Glas g=glas(p-vec2(size.x*.5,0.),step1,.0062);
  float s=dot(p,run)/span-gleam+dot(g.n,run)*.055, hot=exp(-s*s/.0011), warm=exp(-s*s/.012);
  float see=g.id==1.?1.:g.id==3.?.82:g.id==0.?.95:g.id==5.?.9:.6;
  vec3 c=mix(wall[0],wall[1],smoothstep(0.,1.15,length((p-size*vec2(.5,.35))/size)*1.25)), sh=shade(p);
  float calm=1.; for(int i=0;i<3;i++){ vec2 e=abs(p-still[i].xy)-still[i].zw; calm=min(calm,smoothstep(-34.,46.,length(max(e,0.))+min(max(e.x,e.y),0.))); }
  float lit=strong(p)*mix(.12,1.,calm), near=clamp(m*(.8+.4*dot(g.n,normalize(at-p+.01)))+hot*.5+warm*.4,0.,1.)*mix(.45,1.,calm);
  // the panes: a breath of the light behind them, more under the mouse and in the gleam
  c=mix(c,sh,see*(.55+.45*g.edge)*(lit*mix(.05,.035,night)+near*mix(.30,.17,night)));
  c=mix(c,vec3(1.),hot*.10*see*(1.-g.strap)*mix(.5,1.,calm));
  // the slits: light in them, a dark lip above, and its bloom on the stone beside them
  float d=g.d*step1, lip=clamp(.5-.5*dot(g.n,vec2(-.5,-.86)),0.,1.), on=clamp(lit*.95+near,0.,1.);
  c=mix(c,mix(c,sh,mix(.8,.9,night)),exp(-d*d/70.)*on*mix(.11,.07,night)*(1.-g.strap));
  vec3 slit=mix(line,mix(sh,vec3(1.,.99,.92),night*.16*on+.25*near),on*mix(1.,.82,night))*mix(1.,.72+.42*lip,.75);
  c=mix(c,slit,g.strap*clamp(ink*mix(.3,1.,calm)+(lit*.17+near*.40)*mix(.4,1.,calm),0.,.6));

  if(arch.z>0.){
    // A window: pointed arch, frame of light and dark stones as in the houses of Damascus, coloured glass lit from behind.
    vec2 q=p-arch.xy; float w=arch.z, h=arch.w, k=w*.55, R=w+k, x=abs(q.x), y=-q.y;
    float up=y-h, dist=up>0.?length(vec2(x+k,up))-R:x-w, band=w*.17, a=1./px;
    float angle=up>0.?atan(up,x+k)*R:up;
    float low=-y;                                    // below the sill nothing
    if(dist<band+14.&&low<0.){
      float in1=1.-smoothstep(-a,a,dist), in2=1.-smoothstep(-a,a,dist-band), sill=smoothstep(-a,a,y);
      float r=clamp(dist/band,0.,1.), joint=angle/(band*.82)+.20*sin(r*6.2832)*step(0.,up), odd=step(.5,fract(joint*.5+.25));
      vec3 light=mix(vec3(.985,1.,.985),vec3(.13,.36,.30),night), dark=mix(vec3(.80,.915,.84),vec3(.075,.27,.22),night);
      float fj=fract(joint*.5+.25), gap=min(abs(fj-.5),min(fj,1.-fj))*2.*band*.82;
      vec3 stone=mix(light,dark,odd)*(1.-.07*smoothstep(1.6,.0,gap))*(.9+.14*r+.05*hash(vec2(floor(joint),sign(q.x))));
      stone+=glow*m*.25;
      float rim=min(abs(dist),abs(dist-band)); stone=mix(mix(stone,line,.6),stone,smoothstep(.6,1.6+a,rim));
      Glas b=glas(q+vec2(0.,h*.5),w*.86,.0075); int i=int(b.id);
      float t=clamp(eve,0.,1.), high=clamp(y/(h+w*1.2),0.,1.);
      vec3 sky=mix(vec3(1.,.99,.93),vec3(1.,.70,.36),smoothstep(0.,.75,t)); sky=mix(sky,vec3(.42,.52,.80),smoothstep(.75,1.,t)*.75);
      float sun=mix(1.,.62,t)*mix(1.,.80,night), warp=.5+.5*dot(b.n,normalize(vec2(-.5,.8)));
      float s2=dot(q,run)/(w*3.)+.5-(gleam*1.5-.25)+dot(b.n,run)*.14, h2=exp(-s2*s2/.006);
      float br=strong(q*1.7+300.); vec3 col=mix(mix(vec3(.93,.985,.945),vec3(.10,.36,.29),night),pane[i],mix(.34,.20,night))*mix(sky,vec3(1.),.35)*mix(1.,sun,.5)*(.93+.13*warp)*(.95+.08*high)*(.95+.12*br); col=mix(col,shade(q*1.6),br*.12);
      col=mix(col,col*.90,(1.-b.edge)*.4); col+=glow*m*.35+vec3(1.)*h2*.14;
      float core=exp(-dot(q/vec2(w*.95,w*.75)-vec2(0.,-.55),q/vec2(w*.95,w*.75)-vec2(0.,-.55))); col=mix(col,mix(vec3(1.),vec3(.30,.62,.50),night)*sky,core*.34);
      col=mix(col,line*(.8+.3*warp),b.strap*mix(.40,.34,night));
      col*=1.-.14*smoothstep(-w*.10,0.,dist);
      float shade=exp(-max(dist-band,0.)/9.)*.10; c=mix(c,c*(1.-shade),sill*(1.-in2));
      c=mix(c,mix(stone,col,in1),in2*sill);
    }
    vec2 l=vec2(x-w-band-12.,abs(q.y-8.)-8.); float slab=max(l.x,l.y), z=clamp(q.y/16.,0.,1.);
    if(slab<30.){ c*=1.-.09*exp(-max(length(max(l,0.)),0.)/10.)*step(8.,q.y); vec3 st=mix(vec3(.985,1.,.985),vec3(.15,.39,.33),night)*(1.02-.14*z); st=mix(mix(st,line,.55),st,smoothstep(.6,1.6,abs(slab))); c=mix(c,st,1.-smoothstep(-a,a,slab)); }
  }
  o=vec4(c+(hash(gl_FragCoord.xy)-.5)/255.,1.);
}`;
  const rgb = (hex) => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255);
  const calm = matchMedia('(prefers-reduced-motion: reduce)');
  const LOOK = {  // day: pearl and light green. night: deep green, the glass glows
    day: { wall: ['#FBFDFA', '#DDEFE2'], line: '#BFA466', glow: '#86DDA6', ink: .10, light: ['#4FC98A', '#E0AE3C', '#45BFB4', '#E39A84'], pane: ['#FFE7A0', '#8FE0AE', '#5CC39A', '#FFFFFF', '#7FD1B4', '#FFD98A'] },
    night: { wall: ['#0A4437', '#04211B'], line: '#C9A95C', glow: '#8FEDB4', ink: .07, light: ['#8CF0B2', '#FFD98A', '#7FE6DF', '#FFC2B0'], pane: ['#FFE29A', '#79DDA0', '#2FAE86', '#EAFBEF', '#1E8E70', '#FFD98A'] },
    deep: { wall: ['#0C5444', '#06342A'], line: '#C9A95C', glow: '#8FEDB4', ink: .07, light: ['#8CF0B2', '#FFD98A', '#7FE6DF', '#FFC2B0'], pane: ['#FFE29A', '#79DDA0', '#2FAE86', '#EAFBEF', '#1E8E70', '#FFD98A'] },
  };
  const ease = (k) => k * k * (3 - 2 * k), EVERY = 6500, LASTS = 2600;

  window.Glass = (canvas, { arch = () => null, quiet = () => [], always = '' } = {}) => {
    const box = canvas.parentElement, gl = canvas.getContext('webgl2', { alpha: false, antialias: false, depth: false, powerPreference: 'low-power' }); if (!gl) return null;
    const make = (frag) => { const p = gl.createProgram(); for (const [k, s] of [[gl.VERTEX_SHADER, VERT], [gl.FRAGMENT_SHADER, frag]]) { const x = gl.createShader(k); gl.shaderSource(x, s); gl.compileShader(x); gl.attachShader(p, x); } gl.bindAttribLocation(p, 0, 'a'); gl.linkProgram(p); if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw Error([...gl.getAttachedShaders(p)].map((x) => gl.getShaderInfoLog(x)).join() || 'glass'); return p; };
    let u, asked = false, seen = false, scale = 1, wrong = false, slow = 0, last = 0, gleam = -1, started = 0, timer = 0, eve = 0, time = Math.random() * 40, beat = 0;
    const to = { x: 0, y: 0, p: 0 }, is = { x: 0, y: 0, p: 0 };
    try {
      const tile = make(TILE), wall = make(WALL), b = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, b); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW); gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
      const t = gl.createTexture(), f = gl.createFramebuffer(); gl.bindTexture(gl.TEXTURE_2D, t); gl.texStorage2D(gl.TEXTURE_2D, 10, gl.RGBA8, 512, 512); gl.bindFramebuffer(gl.FRAMEBUFFER, f); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, t, 0);
      gl.viewport(0, 0, 512, 512); gl.useProgram(tile); gl.drawArrays(gl.TRIANGLES, 0, 3); gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.deleteFramebuffer(f); gl.generateMipmap(gl.TEXTURE_2D); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
      gl.useProgram(wall); u = Object.fromEntries(['size', 'px', 'step1', 'power', 'gleam', 'night', 'eve', 'at', 'arch', 'wall', 'line', 'glow', 'pane', 'ink', 'light', 'still', 'time'].map((k) => [k, gl.getUniformLocation(wall, k)]));
    } catch (e) { console.warn(e.message); return null; }

    const colours = () => { const night = always === 'deep' || isNight(), l = LOOK[always || (night ? 'night' : 'day')]; gl.uniform3fv(u.wall, l.wall.flatMap(rgb)); gl.uniform3fv(u.pane, l.pane.flatMap(rgb)); gl.uniform3fv(u.light, l.light.flatMap(rgb)); gl.uniform3fv(u.line, rgb(l.line)); gl.uniform3fv(u.glow, rgb(l.glow)); gl.uniform1f(u.ink, l.ink); gl.uniform1f(u.night, night ? 1 : 0); };
    const fit = () => {
      const w = canvas.clientWidth, h = canvas.clientHeight; if (!w || !h) return false;
      const px = Math.min(devicePixelRatio || 1, 1.75, Math.sqrt(2.4e6 / (w * h))) * scale, W = Math.round(w * px), H = Math.round(h * px);
      if (canvas.width !== W || canvas.height !== H) { canvas.width = W; canvas.height = H; gl.viewport(0, 0, W, H); }
      gl.uniform2f(u.size, w, h); gl.uniform1f(u.px, W / w); gl.uniform1f(u.step1, w < 700 ? 170 : 236);
      const e = arch(), a = e?.getBoundingClientRect(), c = canvas.getBoundingClientRect();
      if (a?.width) { const half = Math.min(a.width * .36, a.height * .46), foot = a.bottom - c.top - a.height * .09; gl.uniform4f(u.arch, a.left - c.left + a.width / 2, foot, half, Math.max(0, Math.min(a.height * .82, foot - 24) - half * 1.63)); } else gl.uniform4f(u.arch, 0, 0, 0, 0);
      const q = quiet().slice(0, 3).map((x) => x.getBoundingClientRect()).flatMap((x) => [x.left - c.left + x.width / 2, x.top - c.top + x.height / 2, x.width / 2, x.height / 2]); while (q.length < 12) q.push(-9e3, -9e3, 0, 0); gl.uniform4fv(u.still, q);
      return true;
    };
    function draw(now) {
      asked = false; if (!seen || gl.isContextLost()) return; const dt = Math.min(.12, (now - last) / 1000), run = now - last < 250; last = now;
      if (wrong) { wrong = !fit(); if (wrong) return; colours(); }
      const k = calm.matches ? 1 : 1 - Math.exp(-dt * 7), old = is.p; for (const x of ['x', 'y', 'p']) is[x] += (to[x] - is[x]) * k;
      let busy = Math.abs(to.x - is.x) + Math.abs(to.y - is.y) > .4 || Math.abs(to.p - is.p) > .004; if (old < .01 && to.p) { is.x = to.x; is.y = to.y; }
      if (gleam >= 0) { gleam = (now - started) / LASTS; if (gleam >= 1) { gleam = -1; next(); } else busy = true; }
      gl.uniform2f(u.at, is.x, is.y); gl.uniform1f(u.power, is.p); gl.uniform1f(u.gleam, gleam < 0 ? -9 : -.3 + 1.6 * ease(gleam)); gl.uniform1f(u.eve, eve); if (run) time += dt; gl.uniform1f(u.time, time); gl.drawArrays(gl.TRIANGLES, 0, 3);
      if (run && dt < .25) { slow = slow * .9 + dt * 100; if (slow > 500 && scale > .45) { scale *= .75; slow = 0; wrong = true; } }  // a weak phone gets fewer dots, not fewer frames
      if (busy) ask(); else if (!calm.matches && !document.hidden) { clearTimeout(beat); beat = setTimeout(ask, 26); }
    }
    const ask = () => { if (!asked && seen) { asked = true; requestAnimationFrame(draw); } };
    const next = (wait = EVERY) => { clearTimeout(timer); if (!calm.matches && seen) timer = setTimeout(() => { if (document.hidden) { next(); return; } gleam = 0; started = performance.now(); ask(); }, wait); };
    const again = () => { wrong = true; ask(); };
    const point = (e) => { const r = canvas.getBoundingClientRect(); to.x = e.clientX - r.left; to.y = e.clientY - r.top; to.p = 1; ask(); };
    box.addEventListener('pointermove', (e) => { if (e.pointerType === 'mouse') point(e); }, { passive: true });
    box.addEventListener('pointerdown', (e) => { point(e); if (e.pointerType !== 'mouse') setTimeout(() => { to.p = 0; ask(); }, 900); }, { passive: true });
    box.addEventListener('pointerleave', () => { to.p = 0; ask(); });
    new IntersectionObserver(([e]) => { seen = e.isIntersecting; if (seen) { wrong = true; ask(); next(900); canvas.classList.add('on'); } else { clearTimeout(timer); clearTimeout(beat); gleam = -1; } }).observe(canvas);
    new ResizeObserver(again).observe(canvas); addEventListener('theme', again); document.addEventListener('visibilitychange', ask);
    canvas.addEventListener('webglcontextlost', () => canvas.classList.remove('on'));
    return { ask, again, evening: (k) => { eve = k; ask(); } };
  };
}
