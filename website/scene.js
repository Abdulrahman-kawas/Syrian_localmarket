// Draws the models with WebGL 2: one key light with real shadows, a studio reflection, a transparent ground.
// Grown from the viewer of the Saql engine (3d/saql, MIT). No library.
{
const models = {};
window.addModels = (index, b64) => {
  const s = atob(b64); let at = 0;
  for (const [name, m] of Object.entries(index)) {
    const n = (m.nu + 1) * (m.nv + 1), buf = new ArrayBuffer(n * 20), f = new Int16Array(buf), b = new Uint8Array(buf);
    for (let k = 0; k < 3; k++) { let x = 0; for (let i = 0; i < n; i++) { x = (x + s.charCodeAt(at + i) + (s.charCodeAt(at + n + i) << 8)) & 0xffff; f[i * 10 + k] = x; } at += 2 * n; }
    for (let k = 0; k < 9; k++) { let x = 0; const to = [8, 9, 10, 12, 13, 14, 16, 17, 18][k]; for (let i = 0; i < n; i++) { x = (x + s.charCodeAt(at + i)) & 255; b[i * 20 + to] = x; } at += n; }
    const w = m.nu + 1, ix = new Uint16Array(m.nu * m.nv * 6); let q = 0;
    for (let j = 0; j < m.nv; j++) for (let i = 0; i < m.nu; i++) {
      const a = j * w + i, c = a + w;
      ix.set(m.flip ? [a, c, a + 1, c, c + 1, a + 1] : [a, a + 1, c, c, a + 1, c + 1], q); q += 6;
    }
    models[name] = { buf, ix };
  }
};

// Matrices are column-major arrays of 16.
const mul = (a, b) => { const o = new Float32Array(16); for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) o[c * 4 + r] = a[r] * b[c * 4] + a[4 + r] * b[c * 4 + 1] + a[8 + r] * b[c * 4 + 2] + a[12 + r] * b[c * 4 + 3]; return o; };
const move = (x, y, z) => new Float32Array([1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, x, y, z, 1]);
const size = (x, y = x, z = x) => new Float32Array([x, 0, 0, 0, 0, y, 0, 0, 0, 0, z, 0, 0, 0, 0, 1]);
const turnY = (a) => { const c = Math.cos(a), s = Math.sin(a); return new Float32Array([c, 0, -s, 0, 0, 1, 0, 0, s, 0, c, 0, 0, 0, 0, 1]); };
const turnX = (a) => { const c = Math.cos(a), s = Math.sin(a); return new Float32Array([1, 0, 0, 0, 0, c, s, 0, 0, -s, c, 0, 0, 0, 0, 1]); };
const turnZ = (a) => { const c = Math.cos(a), s = Math.sin(a); return new Float32Array([c, s, 0, 0, -s, c, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]); };
const chain = (...m) => m.reduce(mul);
const lens = (d, aspect, near = .5, far = 14) => new Float32Array([d / aspect, 0, 0, 0, 0, d, 0, 0, 0, 0, (far + near) / (near - far), -1, 0, 0, 2 * far * near / (near - far), 0]);
const KEY = (() => { const v = [-.55, 1, .42], l = Math.hypot(...v); return v.map((x) => x / l); })();
// The light looks at the origin through a box of +-R.
const lightView = (R) => {
  const z = KEY, l = Math.hypot(z[0], z[2]), x = [z[2] / l, 0, -z[0] / l], y = [z[1] * x[2] - z[2] * x[1], z[2] * x[0] - z[0] * x[2], z[0] * x[1] - z[1] * x[0]];
  return new Float32Array([x[0] / R, y[0] / R, -z[0] / (2 * R), 0, x[1] / R, y[1] / R, -z[1] / (2 * R), 0, x[2] / R, y[2] / R, -z[2] / (2 * R), 0, 0, 0, 0, 1]);
};

const VS = `#version 300 es
precision highp float;
layout(location=0) in vec3 pos; layout(location=1) in vec3 nor; layout(location=2) in vec3 col; layout(location=3) in vec3 mat;
uniform mat4 model, view, light; out vec3 P, Q, N, L, C, M;
void main(){ Q=pos*2.; vec4 w=model*vec4(Q,1.); P=w.xyz; N=mat3(model)*nor; C=col; M=mat; vec4 l=light*w; L=l.xyz*.5+.5; O; }`;
const LIT = `#version 300 es
precision highp float; precision highp sampler2DShadow;
in vec3 P, Q, N, L, C, M; out vec4 frag; uniform vec3 eye, key, bounce, tint, inlay, lamp; uniform float kind, texel, fold, art; uniform sampler2DShadow map; uniform sampler2D motif;
float lit(){ if(L.x<0.||L.x>1.||L.y<0.||L.y>1.) return 1.; float s=0.; for(int i=-2;i<=2;i++) for(int j=-2;j<=2;j++) s+=texture(map,vec3(L.xy+vec2(i,j)*texel*2.1,L.z-.0035)); return s/25.; }
vec3 studio(vec3 r,float a){ float soft=mix(.04,.7,a); vec3 c=mix(bounce*.55,vec3(.95,.97,1.),smoothstep(-.6,.9,r.y))*.55;
  c+=vec3(1.,.97,.9)*2.6*smoothstep(.80-soft,.80+soft*.6,dot(r,key)); c+=vec3(.85,.92,1.)*1.1*smoothstep(.82-soft,.82+soft*.6,dot(r,normalize(vec3(.9,.35,-.25)))); return c; }
void main(){
  if(kind<.5){ float d=length(P.xz); float a=(1.-lit())*.42*smoothstep(3.2,1.1,d); frag=vec4(vec3(.03,.03,.05)*a,a); return; }
  vec3 n=normalize(gl_FrontFacing?N:-N), v=normalize(eye-P), r=reflect(-v,n); vec3 base=pow(C*tint,vec3(2.2)); float rough=M.x, metal=M.y, ao=M.z;
  if(kind>1.5&&kind<2.5&&metal>.5&&Q.y<.05){ float d=length(Q.xz), a=atan(Q.z,Q.x), w=fwidth(d)*.8+.0016, e=0.;
    for(int i=0;i<3;i++){ float q=12., t=mod(a+float(i)*6.2831853/36.,6.2831853/q)-3.14159265/q; float x=d*cos(t), y=abs(d*sin(t)); e=max(e,1.-smoothstep(w,w*2.2,abs(x*.62+y*.95-.30-.2*float(i)))); }
    e=max(e,1.-smoothstep(w,w*2.2,abs(d-.93))); e=max(e,1.-smoothstep(w,w*2.2,abs(d-.885))); e=max(e,1.-smoothstep(w,w*2.2,abs(d-.14)));
    float petal=abs(cos(a*8.))*.05+.02; e=max(e,1.-smoothstep(w,w*2.2,abs(d-.06-petal)));
    base*=1.-.6*e; rough=mix(rough,.6,e*.7); }
  if(kind>2.5&&kind<3.5){ float q=110., f=1.-smoothstep(.3,1.1,fwidth(P.y)*q); base*=.96+.13*f*sin((P.x+P.z*.6)*q)*sin(P.y*q); }
  if(kind>5.5&&art>0.&&n.y>.8) base=mix(base,inlay,texture(motif,Q.xz*5.).a*art);
  if(kind>4.5&&kind<5.5&&Q.y>-.03){ float d=length(Q.xz), a=atan(Q.z,Q.x), w=fwidth(d)*.8+.0012, q=6.2831853/fold, e=0., f=0.;
    for(int i=0;i<2;i++){ float t=mod(a+float(i)*q*.5,q)-q*.5, x=d*cos(t), y=abs(d*sin(t)); e=max(e,1.-smoothstep(w,w*2.,abs(x*.55+y-.30-.13*float(i))-.004)); }
    float g=6.2831853/(fold*6.), t=abs(mod(a,g)/g-.5)*2.; f=smoothstep(w*9.,-w*9.,t+abs(d-.875)/.036-1.); e=max(e,1.-smoothstep(w,w*2.,abs(abs(d-.875)-.052)-.003));
    base=mix(base,pow(inlay,vec3(2.2)),max(e*.55,f*.92)); }
  if(kind>3.5&&kind<4.5) base*=.94+.06*sin(P.x*260.)*step(.5,abs(n.y));
  float nl=dot(n,key), s=lit(), nv=clamp(dot(n,v),0.,1.);
  float diff=clamp((nl+.22)/1.22,0.,1.)*mix(.12,1.,s);
  vec3 amb=mix(bounce*.62,vec3(.88,.92,1.),n.y*.5+.5)*.5*ao;
  vec3 glow=base*vec3(1.,.55,.28)*.16*pow(1.-nv,2.)*ao;
  vec3 f0=mix(vec3(.04),base,metal), F=f0+(max(vec3(1.-rough),f0)-f0)*pow(1.-nv,5.);
  vec3 c=base*(1.-metal)*(amb+diff*vec3(1.2,1.12,1.))*mix(1.,ao,.35)+glow+studio(r,rough)*F*mix(ao,1.,.3)*mix(.55,1.,s)*(1.-.55*rough);
  if(lamp.z>0.){ float d=length(P.xz-lamp.xy); c+=(base*.9+.05)*lamp.z*exp(-d*d*5.); }
  c=c*(2.51*c+.03)/(c*(2.43*c+.59)+.14); frag=vec4(pow(clamp(c,0.,1.),vec3(1./2.2)),1.);
}`;
const DARK = `#version 300 es
precision mediump float; void main(){}`;

// keep: the picture stays readable after it is drawn, for screenshots of a design.
window.Scene = function (canvas, keep = false) {
  const gl = canvas.getContext('webgl2', { alpha: true, antialias: true, premultipliedAlpha: true, preserveDrawingBuffer: keep });
  if (!gl) throw Error('no WebGL 2');
  const program = (vs, fs) => {
    const p = gl.createProgram();
    for (const [t, s] of [[gl.VERTEX_SHADER, vs], [gl.FRAGMENT_SHADER, fs]]) {
      const h = gl.createShader(t); gl.shaderSource(h, s); gl.compileShader(h);
      if (!gl.getShaderParameter(h, gl.COMPILE_STATUS) && !gl.isContextLost()) throw Error(gl.getShaderInfoLog(h));
      gl.attachShader(p, h);
    }
    gl.linkProgram(p); const u = {};
    for (const k of ['model', 'view', 'light', 'eye', 'key', 'bounce', 'tint', 'kind', 'texel', 'map', 'inlay', 'fold', 'motif', 'art', 'lamp']) u[k] = gl.getUniformLocation(p, k);
    return { p, u };
  };
  const lit = program(VS.replace('O;', 'gl_Position=view*w;'), LIT), dark = program(VS.replace('O;', 'gl_Position=l;'), DARK);
  const N = 1024, tex = gl.createTexture(), fb = gl.createFramebuffer();
  gl.bindTexture(gl.TEXTURE_2D, tex); gl.texStorage2D(gl.TEXTURE_2D, 1, gl.DEPTH_COMPONENT24, N, N);
  for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE], [gl.TEXTURE_COMPARE_MODE, gl.COMPARE_REF_TO_TEXTURE], [gl.TEXTURE_COMPARE_FUNC, gl.LEQUAL]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
  gl.bindFramebuffer(gl.FRAMEBUFFER, fb); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.TEXTURE_2D, tex, 0); gl.drawBuffers([gl.NONE]); gl.readBuffer(gl.NONE);
  const made = {};
  const mesh = (name) => made[name] ??= (() => {
    const { buf, ix } = models[name], vao = gl.createVertexArray(); gl.bindVertexArray(vao);
    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, buf, gl.STATIC_DRAW);
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, ix, gl.STATIC_DRAW);
    [[3, gl.SHORT, 0], [3, gl.BYTE, 8], [3, gl.UNSIGNED_BYTE, 12], [3, gl.UNSIGNED_BYTE, 16]].forEach(([n, t, o], i) => { gl.enableVertexAttribArray(i); gl.vertexAttribPointer(i, n, t, true, 20, o); });
    return { vao, n: ix.length };
  })();
  models.ground ??= (() => { const buf = new ArrayBuffer(80), f = new Int16Array(buf), b = new Uint8Array(buf); [[-1, -1], [1, -1], [-1, 1], [1, 1]].forEach(([x, z], i) => { f[i * 10] = x * 32767; f[i * 10 + 2] = z * 32767; b[i * 20 + 9] = 127; }); return { buf, ix: new Uint16Array([0, 2, 1, 1, 2, 3]) }; })();
  // A picture on a surface (kind 6). Until it has come, the surface is plain.
  const pictures = {};
  const picture = (src) => pictures[src] ??= (() => {
    const a = { tex: gl.createTexture(), ready: false }, im = new Image();
    im.onload = () => { gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, a.tex); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, im); gl.generateMipmap(gl.TEXTURE_2D); a.ready = true; canvas.dispatchEvent(new Event('picture')); };
    im.src = src; return a;
  })();
  // items: [{mesh, at: matrix, kind?, tint?, inlay?, fold?, art?, ink?}]. lamp: [x, z, strength], a light over the ground. The camera circles `look`; `fit` works out its distance.
  return {
    draw({ items, yaw = 0, pitch = .8, distance = 5, look = [0, 0, 0], floor = 0, reach = 1.7, bounce = [.8, .75, .7], zoom = 2.6, shift = [0, 0], fit, lamp = [0, 0, 0] }) {
      const dpr = Math.min(2, window.devicePixelRatio || 1), w = Math.max(1, Math.round(canvas.clientWidth * dpr)), h = Math.max(1, Math.round(canvas.clientHeight * dpr));
      if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
      if (fit) distance = zoom * Math.max(fit[0] * h / w, fit[1]);  // fit: half the width and height that must stay in view
      const L = lightView(reach), eye = [look[0] - Math.sin(yaw) * Math.cos(pitch) * distance, look[1] + Math.sin(pitch) * distance, look[2] + Math.cos(yaw) * Math.cos(pitch) * distance];
      const P = lens(zoom, w / h); P[8] = -shift[0]; P[9] = -shift[1];
      const V = chain(P, move(0, 0, -distance), turnX(pitch), turnY(yaw), move(-look[0], -look[1], -look[2]));
      const each = (u, all) => { for (const it of all) { const m = mesh(it.mesh); gl.uniformMatrix4fv(u.model, false, it.at); if (u.kind) { gl.uniform1f(u.kind, it.kind ?? 1); gl.uniform3fv(u.tint, it.tint ?? [1, 1, 1]); if (it.inlay) { gl.uniform3fv(u.inlay, it.inlay); gl.uniform1f(u.fold, it.fold ?? 8); } if (it.art) { const a = picture(it.art); gl.uniform1f(u.art, a.ready ? it.ink ?? .1 : 0); gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, a.tex); } } gl.bindVertexArray(m.vao); gl.drawElements(gl.TRIANGLES, m.n, gl.UNSIGNED_SHORT, 0); } };
      gl.enable(gl.DEPTH_TEST); gl.depthMask(true); gl.disable(gl.BLEND);
      gl.bindFramebuffer(gl.FRAMEBUFFER, fb); gl.viewport(0, 0, N, N); gl.clear(gl.DEPTH_BUFFER_BIT); gl.useProgram(dark.p); gl.enable(gl.POLYGON_OFFSET_FILL); gl.polygonOffset(1.5, 3);
      gl.uniformMatrix4fv(dark.u.light, false, L); each(dark.u, items); gl.disable(gl.POLYGON_OFFSET_FILL);
      gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.viewport(0, 0, w, h); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT); gl.useProgram(lit.p);
      gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, tex); gl.uniform1i(lit.u.map, 0); gl.uniform1i(lit.u.motif, 1); gl.uniform3fv(lit.u.lamp, lamp); gl.uniform1f(lit.u.texel, 1 / N);
      gl.uniformMatrix4fv(lit.u.view, false, V); gl.uniformMatrix4fv(lit.u.light, false, L); gl.uniform3fv(lit.u.eye, eye); gl.uniform3fv(lit.u.key, KEY); gl.uniform3fv(lit.u.bounce, bounce);
      each(lit.u, items);
      if (floor !== null) { gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA); gl.depthMask(false); each(lit.u, [{ mesh: 'ground', at: chain(move(0, floor, 0), size(2)), kind: 0 }]); }
      // For pointing: at() says where a point is seen (0..1 from the top left), ray() what lies under one.
      const c = Math.cos(yaw), n = Math.sin(yaw), cp = Math.cos(pitch), sp = Math.sin(pitch), ahead = [n * cp, -sp, -c * cp], right = [c, 0, n], up = [n * sp, cp, -c * sp], k = zoom * h / w;
      return {
        at: (x, y, z) => { const o = V[3] * x + V[7] * y + V[11] * z + V[15]; return [(V[0] * x + V[4] * y + V[8] * z + V[12]) / o / 2 + .5, .5 - (V[1] * x + V[5] * y + V[9] * z + V[13]) / o / 2]; },
        ground: (u, v, y = 0) => { const a = (u * 2 - 1 - shift[0]) / k, b = (1 - v * 2 - shift[1]) / zoom, d = [0, 1, 2].map((i) => ahead[i] + right[i] * a + up[i] * b), t = (y - eye[1]) / d[1]; return t > 0 ? [eye[0] + d[0] * t, eye[2] + d[2] * t] : null; },
      };
    },
    lost: () => gl.isContextLost(),
  };
};
// A flat outline [[x, z], ...] raised to a block with a soft edge. Written here, not loaded: no file is needed for it.
window.addBlock = (name, line, high, soft = .012) => {
  let area = 0; line.forEach(([x, z], i) => { const [p, q] = line[(i + 1) % line.length]; area += p * z - x * q; });
  const L = (area < 0 ? [...line].reverse() : line).map(([x, z]) => [x, -z]), n = L.length, out = [];
  const inset = (d) => L.map((p, i) => { const a = L[(i + n - 1) % n], b = L[(i + 1) % n], side = (s, e) => { const l = Math.hypot(e[0] - s[0], e[1] - s[1]) || 1; return [(e[1] - s[1]) / l, (s[0] - e[0]) / l]; }, u = side(a, p), v = side(p, b), m = [u[0] + v[0], u[1] + v[1]], k = Math.max(.35, 1 + u[0] * v[0] + u[1] * v[1]); return [p[0] - m[0] / k * d, p[1] - m[1] / k * d]; });
  const low = inset(.004), top = inset(.004 + soft), ix = [];
  const point = (p, y, nx, ny, nY) => { out.push([p[0], y, -p[1], nx, ny, nY]); return out.length - 1; };
  for (let i = 0; i < n; i++) {
    const j = (i + 1) % n, l = Math.hypot(low[j][0] - low[i][0], low[j][1] - low[i][1]) || 1, x = (low[j][1] - low[i][1]) / l, z = (low[j][0] - low[i][0]) / l;
    let q = [point(low[i], 0, x, 0, z), point(low[j], 0, x, 0, z), point(low[j], high - soft, x, 0, z), point(low[i], high - soft, x, 0, z)]; ix.push(q[0], q[1], q[2], q[0], q[2], q[3]);
    q = [point(low[i], high - soft, x * .8, .6, z * .8), point(low[j], high - soft, x * .8, .6, z * .8), point(top[j], high, x * .3, .95, z * .3), point(top[i], high, x * .3, .95, z * .3)]; ix.push(q[0], q[1], q[2], q[0], q[2], q[3]);
  }
  // The top: corners are cut off one after the other until a triangle is left.
  const first = out.length, left = top.map((_, i) => i); top.forEach((p) => point(p, high, 0, 1, 0));
  const turn = (a, b, c) => (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]);
  for (let guard = n * n; left.length > 2 && guard; guard--) {
    const i = guard % left.length, a = left[(i + left.length - 1) % left.length], b = left[i], c = left[(i + 1) % left.length], [A, B, C] = [top[a], top[b], top[c]];
    if (turn(A, B, C) <= 0 && guard > n * 2) continue;
    if (guard > n * 2 && left.some((k) => k !== a && k !== b && k !== c && turn(A, B, top[k]) >= 0 && turn(B, C, top[k]) >= 0 && turn(C, A, top[k]) >= 0)) continue;
    ix.push(first + a, first + b, first + c); left.splice(i, 1);
  }
  const buf = new ArrayBuffer(out.length * 20), f = new Int16Array(buf), b8 = new Int8Array(buf), u8 = new Uint8Array(buf);
  out.forEach((v, k) => { for (let i = 0; i < 3; i++) { f[k * 10 + i] = Math.round(v[i] / 2 * 32767); b8[k * 20 + 8 + i] = Math.round(v[3 + i] * 127); u8[k * 20 + 12 + i] = 255; } u8.set([112, 0, 255], k * 20 + 16); });
  models[name] = { buf, ix: new Uint16Array(ix) };
};
window.M3 = { mul, move, size, turnX, turnY, turnZ, chain };
}
