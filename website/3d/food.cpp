// Every model on the website, written as surfaces P(u,v) in the way of the Saql engine (saql/, MIT).
// Usage: food OUT_DIR GROUP   writes GROUP.json and GROUP.bin. `python3 build.py` runs it and packs the result.
#define SAQL_RENDERER
#include "saql/saql.hpp"
#include <algorithm>
#include <cstdint>
#include <string>
#include <vector>
using saql::V;
using saql::tau;
using std::string;
using std::vector;

// --- helpers
static double clamp01(double x) { return x < 0 ? 0 : x > 1 ? 1 : x; }
static double step(double a, double b, double x) { x = clamp01((x - a) / (b - a)); return x * x * (3 - 2 * x); }
static double hash(int x, int y, int s = 0) {
  uint32_t n = uint32_t(x) * 374761393u + uint32_t(y) * 668265263u + uint32_t(s) * 2246822519u;
  n = (n ^ (n >> 13)) * 1274126177u;
  return ((n ^ (n >> 16)) & 0xffffff) / double(0xffffff);
}
static double noise(double x, double y, int s = 0) {  // gradient noise, about -0.7 .. 0.7
  int i = int(floor(x)), j = int(floor(y));
  double f = x - i, g = y - j, a = f * f * f * (f * (f * 6 - 15) + 10), b = g * g * g * (g * (g * 6 - 15) + 10);
  auto dot = [&](int di, int dj) { double t = tau * hash(i + di, j + dj, s); return cos(t) * (f - di) + sin(t) * (g - dj); };
  return (dot(0, 0) * (1 - a) + dot(1, 0) * a) * (1 - b) + (dot(0, 1) * (1 - a) + dot(1, 1) * a) * b;
}
static double fbm(double x, double y, int s = 0) { return noise(x, y, s) + .5 * noise(2.03 * x, 2.03 * y, s + 1) + .25 * noise(4.1 * x, 4.1 * y, s + 2); }
struct Cell { double d, id; };
static Cell cell(double x, double y, int s = 0) {  // distance to the nearest random point, and its number
  int i = int(floor(x)), j = int(floor(y));
  Cell best{9, 0};
  for (int a = -1; a <= 1; a++) for (int b = -1; b <= 1; b++) {
    double px = i + a + hash(i + a, j + b, s), py = j + b + hash(i + a, j + b, s + 7), d = hypot(px - x, py - y);
    if (d < best.d) best = {d, hash(i + a, j + b, s + 13)};
  }
  return best;
}
struct Skin { double r, g, b, rough, metal, ao; };
static Skin skin(unsigned c, double rough, double metal = 0, double ao = 1) { return {double(c >> 16 & 255), double(c >> 8 & 255), double(c & 255), rough, metal, ao}; }
static Skin mix(Skin a, Skin b, double k) {
  k = clamp01(k);
  return {a.r + (b.r - a.r) * k, a.g + (b.g - a.g) * k, a.b + (b.b - a.b) * k, a.rough + (b.rough - a.rough) * k, a.metal + (b.metal - a.metal) * k, a.ao + (b.ao - a.ao) * k};
}
static Skin shade(Skin a, double k) { a.r = std::min(255., a.r * k); a.g = std::min(255., a.g * k); a.b = std::min(255., a.b * k); return a; }

// --- output: planes of small differences, which gzip packs well
static FILE *bin, *index_;
static int count = 0;
static double detail = 1;  // below 1: fewer points, for small screens
template <class P, class C> void mesh(const char *name, int nu, int nv, P p, C c, bool open = false) {
  if (nu > 8) nu = std::max(8, int(lround(nu * detail)));
  if (nv > 8) nv = std::max(8, int(lround(nv * detail)));
  size_t n = size_t(nu + 1) * (nv + 1);
  vector<V> pos(n), nor(n);
  vector<Skin> col(n);
  V mid{0, 0, 0};
  constexpr double h = 1e-4;
  for (int j = 0; j <= nv; j++) for (int i = 0; i <= nu; i++) {
    double u = double(i) / nu, v = double(j) / nv;
    size_t k = size_t(j) * (nu + 1) + i;
    pos[k] = p(u, v);
    V du = p(fmin(1., u + h), v) - p(fmax(0., u - h), v), dv = p(u, fmin(1., v + h)) - p(u, fmax(0., v - h)), x = du.cross(dv);
    double l = sqrt(x.x * x.x + x.y * x.y + x.z * x.z);
    nor[k] = l > 1e-14 ? x * (1 / l) : V{0, 1, 0};
    col[k] = c(pos[k], u, v);
    mid = mid + pos[k] * (1. / n);
  }
  double out = 0;
  for (size_t k = 0; k < n; k++) { V d = pos[k] - mid; out += d.x * nor[k].x + d.y * nor[k].y + d.z * nor[k].z; }
  bool flip = !open && out < 0;
  auto put = [&](auto get) { int last = 0; for (size_t k = 0; k < n; k++) { int x = get(k), d = x - last; last = x; fputc(d & 255, bin); } };
  auto wide = [&](auto get) {
    vector<int> d(n); int last = 0;
    for (size_t k = 0; k < n; k++) { int x = int(lround(std::clamp(get(k) / 2., -1., 1.) * 32767)); d[k] = (x - last) & 0xffff; last = x; }
    for (int x : d) fputc(x & 255, bin);
    for (int x : d) fputc(x >> 8, bin);
  };
  double s = flip ? -127 : 127;
  wide([&](size_t k) { return pos[k].x; }); wide([&](size_t k) { return pos[k].y; }); wide([&](size_t k) { return pos[k].z; });
  put([&](size_t k) { return int(lround(nor[k].x * s)); }); put([&](size_t k) { return int(lround(nor[k].y * s)); }); put([&](size_t k) { return int(lround(nor[k].z * s)); });
  auto byte = [](double x) { return int(lround(std::clamp(x, 0., 255.))); };
  put([&](size_t k) { return byte(col[k].r); }); put([&](size_t k) { return byte(col[k].g); }); put([&](size_t k) { return byte(col[k].b); });
  put([&](size_t k) { return byte(col[k].rough * 255); }); put([&](size_t k) { return byte(col[k].metal * 255); }); put([&](size_t k) { return byte(col[k].ao * 255); });
  fprintf(index_, "%s\"%s\":{\"nu\":%d,\"nv\":%d,\"flip\":%s}", count++ ? "," : "", name, nu, nv, flip ? "true" : "false");
}
// A turned shape: profile(v) gives radius and height.
template <class F, class C> void turned(const char *name, int nu, int nv, F f, C c, bool open = false) {
  mesh(name, nu, nv, [=](double u, double v) { V q = f(v); double a = u * tau, r = std::max(q.x, 1e-4); return V{r * cos(a), q.y, -r * sin(a)}; }, c, open);
}
static V along(const vector<V> &pts, double v) {  // smooth line through points (x = radius, y = height)
  double t = clamp01(v) * (pts.size() - 1); int i = std::min(int(t), int(pts.size()) - 2); double f = t - i;
  auto at = [&](int k) { return pts[std::clamp(k, 0, int(pts.size()) - 1)]; };
  V a = at(i - 1), b = at(i), c = at(i + 1), d = at(i + 2);
  auto s = [&](double w, double x, double y, double z) { return .5 * (2 * x + (y - w) * f + (2 * w - 5 * x + 4 * y - z) * f * f + (3 * x - w - 3 * y + z) * f * f * f); };
  return {s(a.x, b.x, c.x, d.x), s(a.y, b.y, c.y, d.y), 0};
}

// --- sweets
static void sweets() {
  // Brass tray. The engraving is drawn by the shader, so it stays sharp when the tray is empty.
  vector<V> t{{0, 0, 0}, {.35, 0, 0}, {.7, 0, 0}, {.98, .004, 0}, {1.06, .035, 0}, {1.11, .11, 0}, {1.17, .125, 0}, {1.185, .112, 0}, {1.13, .085, 0}, {1.07, -.005, 0}, {.98, -.03, 0}, {.0, -.03, 0}};
  turned("tray", 96, 66, [=](double v) { return along(t, v); }, [](V p, double, double) { double r = hypot(p.x, p.z); return skin(0xD8AE63, .27, 1, 1 - .25 * step(.9, 1.06, r) * step(.12, .02, p.y)); }, true);
  // Baklava: a diamond of thin layers with ground pistachio.
  constexpr double A = .172, B = .122, H = .118;
  mesh("baklava", 56, 30, [](double u, double v) {
    double a = u * tau, k = pow(pow(fabs(cos(a)) / A, 1.35) + pow(fabs(sin(a)) / B, 1.35), -1 / 1.35), q, y;
    if (v < .42) { double w = v / .42; y = H * w; q = 1 + .022 * sin(w * 34) * (1 - w) + .02 * noise(a * 3, w * 5); }
    else { double w = (v - .42) / .58; q = 1 - w; q = std::max(q, .004); y = H + .017 * sin(std::min(1., w * 3) * tau / 4) + .008 * fbm(cos(a) * q * 5, sin(a) * q * 5, 3) + .012 * step(.5, .25, q) * (1 + 1.2 * noise(cos(a) * q * 26, sin(a) * q * 26, 5)); }
    return V{k * q * cos(a), y, -k * q * sin(a)};
  }, [](V p, double u, double v) {
    if (v < .42) { double w = v / .42; Skin s = mix(skin(0xF2CF86, .55), skin(0xB06A1F, .5), .5 + .5 * sin(w * 34 + noise(u * 30, w * 3))); s.ao = .35 + .65 * step(0, .8, w); return s; }
    double q = 1 - (v - .42) / .58, a = u * tau, n = noise(cos(a) * q * 26, sin(a) * q * 26, 5);
    Skin top = mix(skin(0xDE9A3A, .3), skin(0xA95C17, .34), .5 + .9 * fbm(p.x * 14, p.z * 14, 9) + .5 * step(.75, 1, q));
    return mix(top, mix(skin(0x9DB548, .8), skin(0x5E7A22, .85), .5 + n), step(.52 + .1 * n, .36 + .1 * n, q));
  });
  // Bulbul's nest: threads of pastry around whole pistachios.
  mesh("nest", 96, 26, [](double u, double v) {
    double a = u * tau, b = v * tau, f = .0045 * sin(a * 34 + b * 5) + .004 * sin(a * 21 - b * 9 + 1) + .006 * noise(a * 7, b * 3);
    double r = .052 + f, R = .085;
    return V{(R + r * cos(b)) * cos(a), .046 + r * .95 * sin(b), -(R + r * cos(b)) * sin(a)};
  }, [](V p, double u, double v) { double a = u * tau, b = v * tau, f = sin(a * 34 + b * 5) + .8 * sin(a * 21 - b * 9 + 1); Skin s = mix(skin(0x9E5A1B, .5), skin(0xEDB458, .42), .55 + .3 * f); s.ao = .35 + .65 * step(0, .07, p.y); return s; });
  mesh("nuts", 40, 16, [](double u, double v) {
    double a = u * tau, q = std::max(1 - v, .004), x = .062 * q * cos(a), z = .062 * q * sin(a); Cell c = cell(x * 34 + 4, z * 34 + 9, 2);
    return V{x, .052 + .03 * sqrt(std::max(0., 1 - c.d * c.d * 1.25)) + .006 * (1 - q), -z};
  }, [](V p, double, double) { Cell c = cell(p.x * 34 + 4, -p.z * 34 + 9, 2); Skin s = mix(skin(0xA7BE55, .5), skin(0x64802A, .6), c.id * .7 + .5 * c.d); s.ao = 1 - .75 * step(.45, .85, c.d); return s; });
  // Ma'amoul: pressed in a wooden mould, dusted with sugar.
  mesh("maamoul", 96, 28, [](double u, double v) {
    double a = u * tau, w = v, r = .118 * pow(std::max(0., 1 - pow(w, 2.6)), .5), y = .105 * pow(w, .85);
    double flute = pow(fabs(cos(a * 7)), .6), k = step(.12, .3, w) * step(.98, .72, w);
    r = std::max(r * (1 - .1 * k * (1 - flute)), .0006); y -= .006 * k * (1 - flute);
    return V{r * cos(a), y, -r * sin(a)};
  }, [](V p, double u, double v) { double fl = pow(fabs(cos(u * tau * 7)), .6), k = step(.12, .3, v) * step(.98, .72, v);
    Skin s = mix(skin(0xD9A864, .8), skin(0xF0D6A4, .85), .5 + .6 * fbm(p.x * 30, p.z * 30, 4)); s = mix(s, skin(0xFFFDF6, .95), step(.35, .8, v + .5 * noise(p.x * 60, p.z * 60, 8)) * .85);
    s.ao = (1 - .4 * k * (1 - fl)) * (.4 + .6 * step(0, .04, p.y)); return s; });
}

// --- bread that is torn between two people
constexpr double R = 1.02;
static double tear(double z) { return .1 * sin(z * 3.6 + .5) + .045 * sin(z * 10 + 1.2) + .03 * noise(z * 13, 2, 21) * 2; }
static double loaf(double x, double z) {
  double r = clamp01(hypot(x, z) / R), e = pow(1 - pow(r, 5), .5); Cell b = cell(x * 4.2 + 9, z * 4.2 + 4, 31);
  double bubble = b.id > .38 ? .055 * (.4 + b.id) * pow(std::max(0., 1 - b.d * b.d * 2.4), 1.4) : 0;
  return e * (.045 + .02 * fbm(x * 3, z * 3, 17) + bubble) + .02 * step(.75, .97, r) * e;
}
static Skin crust(V p, double, double) {
  double r = hypot(p.x, p.z) / R; Cell b = cell(p.x * 4.2 + 9, p.z * 4.2 + 4, 31); double n = fbm(p.x * 9, p.z * 9, 41);
  Skin s = mix(skin(0xEBC384, .82), skin(0xC98B45, .8), .45 + .8 * fbm(p.x * 2.6, p.z * 2.6, 23) + .35 * step(.8, 1, r));
  if (b.id > .5) s = mix(s, skin(0x6E3E1C, .85), step(.42, .1, b.d + .22 * n) * (.35 + .6 * b.id));
  return mix(s, skin(0xA8662C, .84), step(.25, .6, n) * .5);
}
static void bread() {
  for (int k = -1; k <= 1; k += 2) {
    auto half = [k](double u, double v, double up) {
      double z = (u * 2 - 1) * R * .996, rim = sqrt(R * R - z * z), t = std::clamp(tear(z), -rim * .97, rim * .97), x = t + (k * rim - t) * pow(v, .82), y = loaf(x, z);
      return V{x, y * up + .09 * (1 - z * z) * 0, z};
    };
    string s = k < 0 ? "breadL" : "breadR";
    mesh((s + "top").c_str(), 104, 58, [=](double u, double v) { return half(u, v, 1); }, crust, true);
    mesh((s + "base").c_str(), 60, 20, [=](double u, double v) { return half(u, v, -.45); }, [](V p, double a, double b) { return shade(crust(p, a, b), .9); }, true);
    mesh((s + "crumb").c_str(), 180, 8, [=](double u, double v) {
      V a = half(u, 0, 1), b = half(u, 0, -.45), p = b + (a - b) * v; p.x -= k * .022 * sin(v * tau / 2) * (.6 + 1.2 * noise(u * 70, v * 3, 51)); return p;
    }, [](V, double u, double v) { Skin q = mix(skin(0xFFF1D2, .95), skin(0xE9C98F, .95), .5 + noise(u * 90, v * 4, 61)); q.ao = .8; return q; }, true);
  }
}

// --- what shops sell
static void labneh() {
  vector<V> bowl{{0, .02, 0}, {.3, .02, 0}, {.34, 0, 0}, {.4, .02, 0}, {.62, .13, 0}, {.8, .31, 0}, {.86, .41, 0}, {.85, .435, 0}, {.8, .41, 0}, {.72, .3, 0}, {.4, .14, 0}, {0, .1, 0}};
  turned("bowl", 72, 52, [=](double v) { return along(bowl, v); }, [](V p, double u, double v) { Skin s = mix(skin(0xB5633A, .5), skin(0x8E4526, .55), .5 + fbm(u * 14, p.y * 9, 71)); return v > .6 ? mix(s, skin(0xF4EBD8, .3), .9) : s; }, true);
  auto groove = [](double x, double z) { double r = hypot(x, z), a = atan2(z, x); return .5 + .5 * cos(r * 26 - a); };
  mesh("labneh", 120, 60, [=](double u, double v) { double a = u * tau, r = std::max(.79 * (1 - v), .003), x = r * cos(a), z = r * sin(a);
    return V{x, .37 + .05 * groove(x, z) * step(.0, .12, r) * step(.79, .6, r) + .05 * step(.5, 0, r) + .008 * fbm(x * 6, z * 6, 81), -z}; },
    [=](V p, double, double) { double r = hypot(p.x, p.z), g = groove(p.x, -p.z); Skin s = skin(0xFFFBF0, .5); s.ao = .75 + .25 * g;
      s = mix(s, skin(0xC9A52A, .08), step(.42, .2, g) * step(.66, .55, r) * step(.02, .1, r)); Cell c = cell(p.x * 17, p.z * 17, 91); return c.id > .72 && r < .55 ? mix(s, skin(0x4C6B2B, .9), step(.2, .12, c.d)) : s; });
}
static void tomato() {
  mesh("tomato", 80, 48, [](double u, double v) { double a = u * tau, b = v * tau / 2, l = 1 + .045 * cos(5 * a + .4) * pow(sin(b), .6), r = std::max(.42 * sin(b) * l, .0008), y = -.35 * cos(b);
    y -= .1 * exp(-pow(r / .13, 2)) * (v > .5); return V{r * cos(a), y + .35, -r * sin(a)}; },
    [](V p, double u, double v) { Skin s = mix(skin(0xD8301F, .16), skin(0xE86A2C, .2), .25 + .5 * noise(u * 8, v * 5, 95) + .7 * step(.86, 1, v)); return s; });
  mesh("calyx", 72, 10, [](double u, double v) { double a = u * tau, r = (.05 + .2 * pow(fabs(cos(a * 3)), 5)) * v + .001; return V{r * cos(a), .625 + .05 * v * (1 - v) * 4 - .05 * v + .05 * r, -r * sin(a)}; },
    [](V, double, double v) { return mix(skin(0x3E6B2A, .7), skin(0x6F9A3C, .7), v); }, true);
  turned("stem", 14, 6, [](double v) { return V{v > .95 ? .001 : .02 + .012 * v, .6 + .14 * v, 0}; }, [](V, double, double) { return skin(0x5C7A31, .8); });
}
static void meat() {
  // Slices of beef on a board: the outline of a rib-eye, a rim of fat, veins of fat through the red.
  auto outline = [](double a) { return 1 + .16 * cos(a) + .09 * cos(2 * a + .7) + .05 * cos(3 * a + 2); };
  auto slab = [](double v) { double q = v < .25 ? v / .25 : v < .5 ? 1 : (1 - v) / .5, e = clamp01((v - .25) / .25); return V{std::max(q, .002) * (1 + .03 * sin(e * tau / 2)), v < .25 ? 0 : v < .5 ? .5 - .5 * cos(e * tau / 2) : 1., 0}; };
  mesh("steak", 150, 90, [=](double u, double v) { double a = u * tau; V s = slab(v); double r = .4 * outline(a) * s.x, x = r * cos(a), z = r * sin(a);
    return V{x, s.y * (.085 + .02 * fbm(x * 5, z * 5, 131) * step(1, .8, s.x) - .02 * step(.8, 1.02, s.x)) + .0, -z * .82}; },
    [=](V p, double u, double v) { V s = slab(v); double w = .5 * fbm(p.x * 5, p.z * 5, 137), vein = fabs(noise(p.x * 9 + w, p.z * 7 - w, 139)), thin = fabs(noise(p.x * 21 - w, p.z * 19, 141));
      Skin m = mix(skin(0x9E1F22, .34), skin(0xC23A34, .38), .5 + .8 * fbm(p.x * 12, p.z * 12, 143)); m = mix(m, skin(0xF2D9C8, .5), .85 * step(.05, .012, vein) + .5 * step(.035, .008, thin));
      return mix(m, skin(0xF6E7D4, .45), step(.86, .93, s.x + .05 * noise(u * 22, v * 3, 145))); });
  mesh("board", 120, 40, [=](double u, double v) { double a = u * tau; V s = slab(v); double k = pow(pow(fabs(cos(a)), 7) + pow(fabs(sin(a)), 7), -1 / 7.); return V{.98 * k * cos(a) * s.x, .08 * s.y, -.68 * k * sin(a) * s.x}; },
    [](V p, double, double) { double g = fbm(p.x * 1.6, p.z * 15, 151); return mix(skin(0x8A5B34, .7), skin(0xC2935F, .72), .5 + .9 * g); });
}
static void dish() {
  vector<V> dish{{0, .02, 0}, {.4, .02, 0}, {.46, 0, 0}, {.6, .03, 0}, {.9, .13, 0}, {.93, .15, 0}, {.9, .155, 0}, {.6, .07, 0}, {0, .05, 0}};
  turned("dish", 72, 40, [=](double v) { return along(dish, v); }, [](V p, double, double v) { double r = hypot(p.x, p.z); Skin s = skin(0xF6F2E8, .2); return v > .6 && r > .76 && r < .84 ? skin(0x2C5AA0, .2) : s; }, true);
  mesh("mujaddara", 170, 90, [](double u, double v) { double a = u * tau, r = std::max(.72 * (1 - v), .003), x = r * cos(a), z = r * sin(a); Cell c = cell(x * 24, z * 24, 101);
    return V{x, .06 + .3 * pow(std::max(0., 1 - r * r / .55), .8) + .03 * sqrt(std::max(0., 1 - c.d * c.d * 1.3)) + .02 * fbm(x * 4, z * 4, 103), -z}; },
    [](V p, double, double) { Cell c = cell(p.x * 24, -p.z * 24, 101); double r = hypot(p.x, p.z); Skin s = c.id > .45 ? skin(0xC99E62, .6) : skin(0x54301A, .5); s.ao = 1 - .7 * step(.4, .85, c.d);
      double o = fbm(p.x * 7, p.z * 7, 107); return mix(s, skin(0x4A230E, .35), step(.05, .3, o) * step(.42, .2, r)); });
}

// --- okra in tomato beside rice, in the same dish
static void okra() {
  auto side = [](double x, double z) { return step(-.09, .03, x + .06 * noise(z * 5, 3, 161)); };  // 0 rice, 1 okra
  mesh("stew", 170, 90, [=](double u, double v) { double a = u * tau, r = std::max(.73 * (1 - v), .003), x = r * cos(a), z = r * sin(a), k = side(x, z); Cell c = cell(x * 34 + z * 9, z * 22, 163);
    double dome = pow(std::max(0., 1 - r * r / .56), .7), rice = .07 + .27 * dome + .026 * sqrt(std::max(0., 1 - c.d * c.d * 1.4)), sauce = .08 + .07 * dome + .008 * fbm(x * 5, z * 5, 165);
    return V{x, rice + (sauce - rice) * k, -z}; },
    [=](V p, double, double) { double x = p.x, z = -p.z, k = side(x, z); Cell c = cell(x * 34 + z * 9, z * 22, 163); Skin rice = mix(skin(0xFFFBEE, .55), skin(0xF1E3BE, .6), c.id); rice.ao = 1 - .5 * step(.4, .85, c.d);
      Skin sauce = mix(skin(0xC8391B, .16), skin(0xE2702A, .2), .5 + fbm(x * 9, z * 9, 167)); return mix(rice, sauce, k); });
  mesh("pod", 40, 22, [](double u, double v) { double a = u * tau, w = v, r = (w < .1 ? .035 + .1 * w : .052 * pow(1 - (w - .1) / .9, .62) + .001) * (1 + .13 * cos(5 * a)); r = w < .01 || w > .995 ? .0008 : r;
    return V{(w - .45) * .36, r * sin(a) + .03 * sin(w * tau / 2), r * cos(a)}; },
    [](V, double u, double v) { Skin s = mix(skin(0x5F8A34, .45), skin(0x8DB04E, .5), .5 + .5 * cos(5 * u * tau)); return v < .12 ? skin(0x9DB56A, .7) : s; });
}

// --- nine small things that go with the handover number: easy to tell apart, even without reading
static void charms() {
  auto tube = [](const char *name, V a, V b, V c, double r, unsigned colour) {  // a stem along a curve
    mesh(name, 14, 20, [=](double u, double v) { double w = 1 - v, t = u * tau; V p = a * (w * w) + b * (2 * w * v) + c * (v * v), d = (b - a) * w + (c - b) * v; double l = hypot(d.x, d.y), k = v < .001 || v > .999 ? .02 : 1;
      return V{p.x - d.y / l * r * k * cos(t), p.y + d.x / l * r * k * cos(t), p.z + r * k * sin(t)}; }, [=](V, double, double v) { return shade(skin(colour, .75), .85 + .3 * v); });
  };
  mesh("grain", 28, 20, [](double u, double v) { double a = u * tau, r = std::max(.088 * pow(sin(v * tau / 2), .75) * (1 - .35 * v), .0006); return V{r * cos(a) * (1 - .16 * pow(std::max(0., sin(a)), 6)), .34 * v, r * .8 * sin(a)}; },
    [](V, double u, double v) { Skin s = mix(skin(0xE9B53C, .5), skin(0xB97A1C, .55), .5 + .5 * cos(u * tau * 6)); return shade(s, .8 + .3 * v); });
  tube("stalk", {.03, 0, 0}, {-.05, .5, 0}, {0, 1.0, 0}, .022, 0xC08A2A);
  // An oval loaf with three cuts.
  auto cut = [](V p) { double k = 0; for (int i = -1; i <= 1; i++) k = std::max(k, step(.11, .02, fabs(p.x - i * .46 + p.z * .55)) * step(.32, .16, fabs(p.z))); return k * step(.3, .42, p.y); };
  auto body = [](double u, double v) { double a = u * tau, r = pow(std::max(0., sin(v * tau / 2)), .62) + .0008; return V{-.95 * cos(v * tau / 2), std::max(.05 * r, .3 + .31 * r * sin(a) - .02), .43 * r * cos(a)}; };
  mesh("loaf", 110, 130, [=](double u, double v) { V p = body(u, v); p.y -= .055 * cut(p); return p; },
    [=](V p, double u, double v) { V b = body(u, v); Skin s = mix(skin(0xD98F3E, .55), skin(0xA85A1E, .5), step(.1, .55, b.y) * .8 + .5 * fbm(p.x * 5, p.z * 5, 171)); s = mix(s, skin(0xF7DDAA, .85), cut(b)); s.ao = .45 + .55 * step(0, .16, b.y); return s; });
  // Fish: standing on its side, as in a picture.
  auto tall = [](double t) { return .33 * pow(sin(clamp01(t * .93 + .035) * tau / 2), .8) * (1 - .35 * t) + .035; };
  mesh("fish", 72, 100, [=](double u, double v) { double a = u * tau, h = tall(v) * (v < .004 || v > .996 ? .02 : 1); return V{-.85 + 1.4 * v, .42 + h * sin(a) * 1.12, .42 * h * cos(a)}; },
    [=](V p, double, double v) { double h = tall(v), y = (p.y - .42) / (h * 1.12); Cell c = cell(p.x * 15, p.y * 15, 175);
      Skin s = mix(skin(0xEFF4F4, .22, .25), skin(0x2E7FA3, .24, .25), step(-.35, .35, y + .1 * noise(p.x * 6, 1, 177))); s = shade(s, .86 + .25 * c.d);
      if (p.x < -.42) s = mix(skin(0xE2ECEC, .3), skin(0x24708F, .3), step(-.3, .3, y)); s = mix(s, skin(0x14455A, .4), step(.022, .01, fabs(p.x + .4 + .25 * y * y * .3)) * step(1, .7, fabs(y))); return s; });
  mesh("eye", 32, 14, [](double u, double v) { double a = u * tau, r = std::max(.078 * v, .0004); return V{r * cos(a), r * sin(a), .03 * sqrt(1 - v * v * .98)}; }, [](V, double, double v) { return mix(skin(0x11161B, .06), skin(0xFFFFFF, .12), step(.5, .58, v)); }, true);
  mesh("tail", 40, 22, [](double u, double v) { double w = u * 2 - 1, l = v; return V{.5 + l * (.3 + .17 * fabs(w)), .42 + w * (.05 + .34 * l), .012 * (1 - l) * cos(w * 20)}; }, [](V, double u, double v) { return shade(mix(skin(0x2E7FA3, .4), skin(0x16526E, .45), v), .85 + .25 * pow(fabs(sin(u * 40)), 2)); }, true);
  mesh("fin", 40, 14, [](double u, double v) { return V{-.35 + .62 * u + .1 * v, .42 + .3 + v * .17 * pow(sin((.12 + .88 * u) * tau / 2), .7), 0}; }, [](V, double u, double v) { return shade(mix(skin(0x2E7FA3, .4), skin(0x16526E, .45), v), .85 + .25 * pow(fabs(sin(u * 40)), 2)); }, true);
  vector<V> egg{{0, 0, 0}, {.2, .012, 0}, {.36, .1, 0}, {.435, .29, 0}, {.4, .52, 0}, {.29, .74, 0}, {.2, .92, 0}, {.12, .99, 0}, {0, 1, 0}};
  mesh("aubergine", 64, 48, [=](double u, double v) { V q = along(egg, v); double a = u * tau, r = std::max(q.x, .0006); return V{r * cos(a) + .16 * q.y * q.y, q.y, -r * sin(a)}; }, [](V p, double u, double) { return mix(skin(0x3B1A52, .1), skin(0x6D3B86, .16), .35 + .6 * noise(u * 5, p.y * 2, 181)); });
  mesh("cap", 80, 12, [](double u, double v) { double a = u * tau, r = (.1 + .17 * pow(fabs(cos(a * 2.5)), 3)) * v + .001; return V{r * cos(a), .06 - .9 * r * r / .17 * .55 - .02 * v, -r * sin(a)}; }, [](V, double, double v) { return mix(skin(0x4B7A2E, .6), skin(0x6C9A3E, .65), v); }, true);
  tube("nub", {0, .03, 0}, {.02, .13, 0}, {.07, .22, 0}, .042, 0x4E7A2E);
  mesh("cherry", 56, 40, [](double u, double v) { double a = u * tau, b = v * tau / 2, r = std::max(.27 * sin(b), .0006); return V{r * cos(a), .25 - .25 * cos(b) - .075 * exp(-pow(r / .08, 2)) * (v > .5), -r * sin(a)}; }, [](V, double u, double v) { return mix(skin(0xA30F2D, .07), skin(0xD12A48, .1), .4 + .7 * noise(u * 5, v * 4, 185)); });
  tube("stemL", {-.3, .44, 0}, {-.22, .95, 0}, {.16, 1.22, 0}, .017, 0x5A7D2C);
  tube("stemR", {.3, .4, .06}, {.34, .85, .04}, {.16, 1.22, 0}, .017, 0x5A7D2C);
  mesh("leaf", 20, 28, [](double u, double v) { double w = u * 2 - 1, h = .17 * pow(sin((.02 + .97 * v) * tau / 2), .8); return V{.62 * v, .09 * sin(v * tau / 2) + .35 * fabs(w) * h, w * h}; }, [](V, double u, double v) { double w = fabs(u * 2 - 1); return mix(skin(0x9DBF5E, .5), skin(0x4F7F2B, .42), step(.03, .16, w) * (.75 + .25 * sin((v * 9 - w * 1.6) * tau))); }, true);
  vector<V> pot{{0, .02, 0}, {.3, .02, 0}, {.34, 0, 0}, {.42, .03, 0}, {.7, .22, 0}, {.8, .45, 0}, {.82, .56, 0}, {.8, .575, 0}, {.76, .55, 0}, {.7, .4, 0}, {.4, .16, 0}, {0, .12, 0}};
  turned("pot", 64, 48, [=](double v) { return along(pot, v); }, [](V p, double, double v) { if (v > .62) return skin(0xF6F1E4, .25); return p.y > .4 && p.y < .47 ? skin(0xF6F1E4, .2) : skin(0x2566A0, .18); }, true);
  mesh("soup", 60, 34, [](double u, double v) { double a = u * tau, r = std::max(.76 * (1 - v), .002); return V{r * cos(a), .455 + .006 * fbm(r * cos(a) * 5, r * sin(a) * 5, 191), -r * sin(a)}; },
    [](V p, double, double) { double r = hypot(p.x, p.z), a = atan2(p.z, p.x), arm = .5 + .5 * cos(r * 17 - a); Skin s = mix(skin(0xE59A22, .14), skin(0xF0B640, .18), .5 + fbm(p.x * 4, p.z * 4, 193)); s = mix(s, skin(0xFFF6E2, .3), step(.72, .92, arm) * step(.5, .4, r)); Cell c = cell(p.x * 9, p.z * 9, 195); return c.id > .7 && r < .62 ? mix(s, skin(0x4C7A2B, .8), step(.17, .1, c.d)) : s; }, true);
  mesh("olive", 44, 30, [](double u, double v) { double a = u * tau, b = v * tau / 2, r = std::max(.19 * sin(b) * (1 + .1 * cos(b)), .0006); return V{r * cos(a), -.25 * cos(b), -r * sin(a)}; }, [](V, double u, double v) { return mix(skin(0x3E4A17, .14), skin(0x6F7C27, .2), .45 + noise(u * 5, v * 5, 197)); });
  tube("twig", {-.55, .12, 0}, {-.05, .45, 0}, {.6, 1.02, 0}, .026, 0x6B5A2A);
}
static void milk() {
  vector<V> glass{{0, 0, 0}, {.27, 0, 0}, {.325, .02, 0}, {.335, .08, 0}, {.335, .4, 0}, {.335, .68, 0}, {.3, .82, 0}, {.2, .96, 0}, {.165, 1.05, 0}, {.165, 1.13, 0}, {.185, 1.15, 0}, {.17, 1.18, 0}, {0, 1.18, 0}};
  turned("bottle", 64, 60, [=](double v) { return along(glass, v); }, [](V p, double, double) { return p.y < .86 ? skin(0xFBFAF4, .07) : mix(skin(0xFBFAF4, .07), skin(0xA9C6CC, .05), step(.86, .9, p.y)); });
  vector<V> lid{{.2, 1.13, 0}, {.212, 1.13, 0}, {.212, 1.2, 0}, {.205, 1.25, 0}, {.17, 1.262, 0}, {0, 1.255, 0}};
  turned("lid", 48, 24, [=](double v) { return along(lid, v); }, [](V, double u, double) { return shade(skin(0x2A56B8, .3, .3), .9 + .2 * cos(u * tau * 24)); });
}

// --- the round table of the app. White, coloured by the governorate; the inlay is drawn by the shader.
static void table() {
  vector<V> t{{0, 0, 0}, {.4, 0, 0}, {.8, 0, 0}, {.94, 0, 0}, {.965, .004, 0}, {.985, 0, 0}, {1, -.02, 0}, {.995, -.045, 0}, {.96, -.07, 0}, {.6, -.08, 0}, {0, -.08, 0}};
  turned("table", 128, 60, [=](double v) { return along(t, v); }, [](V p, double, double) { return skin(0xFFFFFF, .34, 0, p.y < -.05 ? .5 : 1); }, true);
}

// --- factories
static void can() {
  vector<V> can{{0, 0, 0}, {.2, 0, 0}, {.215, .012, 0}, {.205, .03, 0}, {.205, .04, 0}, {.205, .3, 0}, {.205, .54, 0}, {.205, .55, 0}, {.216, .568, 0}, {.208, .58, 0}, {.195, .56, 0}, {0, .558, 0}};
  turned("can", 56, 44, [=](double v) { return along(can, v); }, [](V p, double u, double) {
    bool label = p.y > .055 && p.y < .525 && hypot(p.x, p.z) > .18; if (!label) return skin(0xC9CCCE, .25, 1);
    double a = (u - .25) * tau, y = p.y - .29; Skin s = skin(0xB8322A, .4); if (fabs(p.y - .29) > .2) s = skin(0xF3E3BE, .45);
    double d = hypot(a * .2, y); if (d < .125) s = skin(0xF7EBCB, .45); if (d < .1) { Cell c = cell(a * 4.4 + 3, y * 22 + 5, 111); s = c.d < .47 ? skin(0xD9A84E, .5) : skin(0x8C5A22, .5); } return s; });
}
static void factory() {
  can();
  mesh("panel", 2, 2, [](double u, double v) { return V{u - .5, 0, v - .5}; }, [](V, double, double) { return skin(0xC49A66, .92); }, true);
  mesh("sack", 96, 72, [](double u, double v) {
    double a = u * tau, y = v, neck = step(.88, .7, y), flare = step(.8, 1, y), belly = .84 + .16 * sin(clamp01(y / .72) * tau / 2);
    double r = .13 + (.43 * belly - .13) * neck + .15 * flare * (1 + .3 * cos(a * 6 + 1)), pleat = step(.6, .8, y) * .05 * cos(a * 14) * (.4 + flare);
    double k = pow(pow(fabs(cos(a)), 2.7) + pow(fabs(sin(a)), 2.7), -1 / 2.7);
    r = r * (1 + (k - 1) * .8 * neck) + pleat + .016 * fbm(a * 2.4, y * 5, 121) * neck;
    double base = v < .06 ? sqrt(std::max(0., 1 - pow(1 - v / .06, 2))) : 1;
    return V{std::max(r * (.72 + .28 * base) * (v < .02 ? v / .02 + .002 : 1), .001) * cos(a), .93 * std::max(0., y - .03), -.78 * std::max(r * (.72 + .28 * base) * (v < .02 ? v / .02 + .002 : 1), .001) * sin(a)};
  }, [](V p, double u, double v) { Skin s = mix(skin(0xD9BE8E, .95), skin(0xB99762, .95), .5 + fbm(u * 18, v * 9, 125)); s.ao = (.5 + .5 * step(0, .12, v)) * (1 - .45 * step(.06, .0, fabs(v - .8))); return s; });
  mesh("cord", 48, 12, [](double u, double v) { double a = u * tau, b = v * tau; return V{(.185 + .022 * cos(b)) * cos(a), .728 + .026 * sin(b), -.78 * (.185 + .022 * cos(b)) * sin(a)}; }, [](V, double u, double v) { return shade(skin(0x8A2E2A, .8), .85 + .25 * sin(u * 200 + v * 6)); });
}

// --- where food goes that people cannot eat any more: an Awassi sheep, white with a brown head, at a tub
static double curls(double x, double y, double z) {  // round locks of wool, seamless all around the body
  double best = 9; int i = int(floor(x)), j = int(floor(y)), k = int(floor(z));
  for (int a = -1; a <= 1; a++) for (int b = -1; b <= 1; b++) for (int c = -1; c <= 1; c++) {
    int m = (k + c) * 57 + 11; double px = i + a + hash(i + a, j + b, m), py = j + b + hash(i + a, j + b, m + 1), pz = k + c + hash(i + a, j + b, m + 2);
    best = std::min(best, (px - x) * (px - x) + (py - y) * (py - y) + (pz - z) * (pz - z));
  }
  return sqrt(std::max(0., 1 - best * 1.15));
}
static void sheep() {
  auto ball = [](const char *name, int nu, int nv, V r, V at, double f, double lift, Skin deep, Skin light) {
    auto p = [=](double u, double v) { double a = u * tau, b = v * tau / 2, s = std::max(sin(b), .002); V d{-cos(b), s * sin(a), s * cos(a)}; double k = 1 + lift * (curls(d.x * r.x * f + 9, d.y * r.y * f + 9, d.z * r.z * f + 9) - .6);
      return V{at.x + d.x * r.x * k, at.y + d.y * r.y * k * (d.y < 0 ? .88 : 1), at.z + d.z * r.z * k}; };
    mesh(name, nu, nv, p, [=](V, double u, double v) { double a = u * tau, b = v * tau / 2, s = sin(b); V d{-cos(b), s * sin(a), s * cos(a)}; double c = curls(d.x * r.x * f + 9, d.y * r.y * f + 9, d.z * r.z * f + 9);
      Skin q = mix(deep, light, .25 + .85 * c); q.ao = (.35 + .65 * c) * (.72 + .28 * step(-.9, .2, d.y)); return q; });
  };
  Skin d = skin(0xC9B48F, .95), l = skin(0xFBF4E4, .95);
  ball("wool", 150, 104, {.68, .43, .41}, {0, .84, 0}, 9.5, .1, d, l);
  ball("chest", 84, 60, {.32, .37, .31}, {.47, .89, 0}, 9.5, .1, d, l);
  ball("rump", 56, 40, {.14, .27, .21}, {-.66, .7, 0}, 9.5, .11, d, l);
  // The head hangs from the neck (0,0,0) towards +x; it is turned as one piece.
  Skin brown = skin(0x7A4524, .75), dun = skin(0xA9683A, .75);
  vector<V> bone{{.002, 0, 0}, {.1, .015, 0}, {.148, .1, 0}, {.158, .24, 0}, {.138, .42, 0}, {.108, .62, 0}, {.096, .8, 0}, {.092, .91, 0}, {.066, .985, 0}, {.002, 1, 0}};
  auto skull = [=](double u, double v) { double a = u * tau; V q = along(bone, v); double h = std::max(q.x, .001), t = q.y;
    return V{-.1 + .54 * t, .035 * sin(t * tau / 2) - .06 * t + h * sin(a) * (1.04 + (sin(a) < 0 ? .1 * step(.15, .4, t) * step(.75, .5, t) : 0)), h * .84 * cos(a)}; };
  mesh("face", 56, 60, skull, [=](V p, double u, double v) { Skin s = mix(brown, dun, step(.35, .95, v) * .7 + .35 * fbm(u * 9, v * 9, 211)); s = mix(s, skin(0x3E281C, .4), step(.93, .97, v)); double t = (p.x + .1) / .54, y = p.y + .06 * t; s = mix(s, skin(0x2C1A12, .7), step(.012, .004, fabs(y + .04)) * step(.78, .84, t)); return mix(s, skin(0x140C08, .5), step(.026, .016, hypot(t - .965, fabs(p.z) * 1.6 - .06) + fabs(y - .03) * .5)); });
  ball("neck", 72, 48, {.27, .21, .2}, {-.17, .02, 0}, 9.5, .11, d, l);
  mesh("ear", 24, 28, [](double u, double v) { double w = u * 2 - 1, h = .062 * pow(sin((.06 + .92 * v) * tau / 2), .7); return V{w * h, -.27 * v, .06 * sin(v * tau / 3) - .3 * w * w * h}; }, [=](V, double u, double v) { return mix(brown, dun, .5 * fabs(u * 2 - 1) + .3 * v); }, true);
  mesh("bead", 20, 14, [](double u, double v) { double a = u * tau, b = v * tau / 2, r = std::max(.024 * sin(b), .0003); return V{r * cos(a), -.024 * cos(b), r * sin(a)}; }, [](V, double, double) { return skin(0x120C08, .06); });
  vector<V> leg{{.001, 0, 0}, {.058, 0, 0}, {.062, .03, 0}, {.048, .09, 0}, {.043, .12, 0}, {.04, .28, 0}, {.05, .4, 0}, {.075, .56, 0}, {.001, .6, 0}};
  turned("leg", 26, 40, [=](double v) { return along(leg, v); }, [](V p, double, double) { return p.y < .1 ? skin(0x33261D, .5) : mix(skin(0xE4D3B4, .9), skin(0xF7EDD8, .9), p.y * 2); });
  // A tub cut from an old tyre, as they are used everywhere.
  vector<V> tub{{0, .05, 0}, {.34, .05, 0}, {.42, .09, 0}, {.47, .2, 0}, {.47, .24, 0}, {.5, .262, 0}, {.535, .25, 0}, {.55, .18, 0}, {.53, .06, 0}, {.46, 0, 0}, {0, 0, 0}};
  turned("tub", 96, 50, [=](double v) { return along(tub, v); }, [](V p, double u, double v) { Skin s = skin(0x34383B, .62); if (v > .66 && p.y > .05) s = shade(s, .8 + .4 * step(-.2, .3, sin(u * tau * 28 + p.y * 30))); s.ao = v < .4 ? .55 + .45 * step(.05, .24, p.y) : 1; return s; }, true);
  mesh("crust", 34, 18, [](double u, double v) { double a = u * tau, b = v * tau / 2, k = 1 + .22 * noise(a * 1.4 + 3, v * 4, 221) + .1 * noise(a * 4, v * 9, 223), r = std::max(sin(b), .003) * k; return V{.15 * r * cos(a), -.045 * cos(b) * k, .11 * r * sin(a)}; },
    [](V p, double u, double v) { return mix(skin(0xE6C48A, .9), skin(0xA5662B, .85), .4 + .9 * fbm(p.x * 16 + u, p.z * 16 + v, 225)); });
}
// --- a shawarma: thin bread rolled around meat, half in its paper
static void wrap() {
  auto roll = [](double u, double v, double r0) { double a = u * tau, x = -.8 + 1.6 * v, r = r0 * (1 - .22 * step(.55, 0, v)) * (1 + .02 * sin(a * 3 + x * 6)); return V{x, r + r * sin(a) * .94, r * cos(a)}; };
  mesh("roll", 84, 90, [=](double u, double v) { V p = roll(u, v, .235); double a = u * tau; p.y += .012 * step(.25, .35, a / tau) * step(.8, .5, v); return p; },
    [](V p, double u, double v) { double n = fbm(u * 5, p.x * 3, 231); Cell c = cell(u * 13, p.x * 6, 233); Skin s = mix(skin(0xF0D6A2, .8), skin(0xD9A661, .78), .45 + .8 * n); s = mix(s, skin(0x8A5122, .8), c.id > .55 ? step(.34, .1, c.d) * .75 : 0); return shade(s, 1 - .25 * step(.02, .0, fabs(u - .3))); }, true);
  mesh("filling", 64, 24, [=](double u, double v) { double a = u * tau, r = std::max(.222 * (1 - v), .002), y = r * sin(a), z = r * cos(a); Cell c = cell(y * 17 + 5, z * 17 + 5, 235); return V{.775 + .075 * sqrt(std::max(0., 1 - c.d * c.d * 1.2)) * (1 - .5 * step(.17, .22, r)), .235 + y * .94, z}; },
    [](V p, double, double) { double y = (p.y - .235) / .94; Cell c = cell(y * 17 + 5, p.z * 17 + 5, 235); Skin s = c.id < .5 ? mix(skin(0x8C4A22, .45), skin(0xC98246, .45), c.id * 2) : c.id < .68 ? skin(0xFDF6E6, .4) : c.id < .84 ? skin(0x7FA23C, .4) : skin(0xD5432B, .35); s.ao = 1 - .6 * step(.4, .8, c.d); return s; }, true);
  mesh("paper", 108, 60, [=](double u, double v) { double w = v * .62, a = u * tau; V p = roll(u, w, .25 + .012 * noise(a * 3, v * 7, 241)); double end = step(.12, 0, v); p.y = .235 + (p.y - .235) * (1 - .8 * end); p.z *= 1 + .25 * end; p.x += v > .97 ? .02 * sin(a * 23) : 0; return p; },
    [](V p, double u, double v) { double w = fabs(noise(u * 16, v * 6, 243)); Skin s = mix(skin(0xF7F3E8, .7), skin(0xD9D2BF, .7), step(.12, .0, w) * .6); double y = v * 9 + u * 3; return fabs(y - floor(y) - .5) < .13 ? mix(s, skin(0x2E6B4F, .6), .85) : s; }, true);
}

int main(int n, char **arg) {
  if (n != 3) return 1;
  string d = arg[1], what = arg[2];
  bin = fopen((d + "/" + what + ".bin").c_str(), "wb"); index_ = fopen((d + "/" + what + ".json").c_str(), "w");
  if (!bin || !index_) return 2;
  fputc('{', index_);
  if (what == "tray") sweets();
  else if (what == "bread") bread();
  else if (what == "factory") factory();
  else if (what == "animals") sheep();
  else if (what == "wrap") wrap();
  else if (what == "shop") { labneh(); tomato(); meat(); dish(); okra(); charms(); milk(); }
  else if (what == "app") { detail = .72; table(); sweets(); bread(); labneh(); tomato(); dish(); okra(); can(); milk(); }
  else return 3;
  fputc('}', index_); fclose(bin); fclose(index_);
}
