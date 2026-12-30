"""The streets of Syria's fourteen cities as small packs, for when the map server cannot be reached.
Reads OpenFreeMap (OpenMapTiles over OpenStreetMap), drops what our drawing does not use, writes website/streets/*.json

    python3 website/tools/streets.py      fetched tiles are kept in a folder of the system's temporary directory
"""
import base64, concurrent.futures as cf, gzip, json, math, os, re, tempfile, time, urllib.request
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'streets'); CACHE = os.path.join(tempfile.gettempdir(), 'lamma-tiles')
URL = json.load(urllib.request.urlopen(urllib.request.Request('https://tiles.openfreemap.org/planet', headers={'User-Agent': 'map-pack/1.0'}), timeout=30))['tiles'][0]
KEEP = {  # layer: the properties that website/market/map.js reads
    'transportation': {'class'}, 'transportation_name': {'name', 'name:ar', 'name:en', 'class'}, 'building': {'render_height', 'render_min_height'}, 'landuse': {'class'}, 'landcover': {'class'}, 'park': set(), 'water': {'class'},
    'waterway': {'class'}, 'boundary': {'admin_level'}, 'poi': {'class', 'name', 'name:ar', 'name:en'}, 'water_name': {'name', 'name:ar', 'name:en', 'class'}, 'place': {'class', 'name', 'name:ar', 'name:en'}}
ONLY = {  # classes that map.js draws
    'transportation': 'minor service path secondary tertiary motorway trunk primary', 'landuse': 'residential suburb neighbourhood commercial industrial', 'landcover': 'wood grass farmland',
    'poi': 'place_of_worship hospital pharmacy school college park bakery', 'place': 'suburb quarter neighbourhood hamlet town village city'}
ONLY = {k: {x.encode() for x in v.split()} for k, v in ONLY.items()}
def varint(b, i):
    n = s = 0
    while True:
        c = b[i]; i += 1; n |= (c & 127) << s; s += 7
        if c < 128: return n, i
def enc(n):
    o = bytearray()
    while n > 127: o.append(n & 127 | 128); n >>= 7
    o.append(n); return bytes(o)
def fields(b):
    i = 0
    while i < len(b):
        k, i = varint(b, i); f, w = k >> 3, k & 7
        if w == 0: v, i = varint(b, i)
        elif w == 2: n, i = varint(b, i); v = b[i:i + n]; i += n
        elif w == 5: v = b[i:i + 4]; i += 4
        else: v = b[i:i + 8]; i += 8
        yield f, w, v
def put(f, w, v): return enc(f << 3 | w) + (enc(v) if w == 0 else enc(len(v)) + v if w == 2 else v)
def packed(b):
    o = []; i = 0
    while i < len(b): n, i = varint(b, i); o.append(n)
    return o
def slim(raw, z):
    out = b''
    for f, w, layer in fields(raw):
        parts = list(fields(layer)); name = next(v for a, _, v in parts if a == 1).decode()
        if name not in KEEP or z < 9 and name in ('landcover', 'landuse', 'park', 'poi', 'building') or z < 12 and name in ('landcover', 'poi'): continue
        keys = [v.decode() for a, _, v in parts if a == 3]; vals = [v for a, _, v in parts if a == 4]; nk, nv, feats = {}, {}, b''
        for a, _, feat in parts:
            if a != 2: continue
            if name in ONLY:
                t = next((packed(v) for x, _, v in fields(feat) if x == 2), []); cls = next((next(v for _, _, v in fields(vals[u])) for k, u in zip(t[::2], t[1::2]) if keys[k] == 'class'), b'')
                if cls not in ONLY[name] or name == 'place' and cls not in ((b'city', b'town') if z < 9 else (b'city', b'town', b'village') if z < 12 else ONLY[name]) or name == 'transportation' and z < 9 and cls not in (b'motorway', b'trunk', b'primary'): continue
            fo = b''
            for x, y, v in fields(feat):
                if x == 1: continue
                if x == 2:
                    t = packed(v); keep = []
                    for k, u in zip(t[::2], t[1::2]):
                        if keys[k] in KEEP[name] and not (keys[k] == 'class' and name == 'building'): keep += [nk.setdefault(keys[k], len(nk)), nv.setdefault(vals[u], len(nv))]
                    if keep: fo += put(2, 2, b''.join(map(enc, keep)))
                else: fo += put(x, y, v)
            feats += put(2, 2, fo)
        out += put(3, 2, b''.join(put(a, w2, v) for a, w2, v in parts if a in (1, 5, 15)) + feats + b''.join(put(3, 2, k.encode()) for k in nk) + b''.join(put(4, 2, v) for v in nv))
    return out
def get(t):
    z, x, y = t; p = f'{CACHE}/{z}_{x}_{y}'
    if os.path.exists(p): return t, open(p, 'rb').read()
    for n in range(4):
        try:
            r = urllib.request.urlopen(urllib.request.Request(URL.format(z=z, x=x, y=y), headers={'User-Agent': 'map-pack/1.0', 'Accept-Encoding': 'gzip'}), timeout=30); b = r.read()
            b = gzip.decompress(b) if b[:2] == b'\x1f\x8b' else b; open(p, 'wb').write(b); return t, b
        except Exception as e: err = e; time.sleep(1 + n)
    raise err
def at(z, lat, lng): n = 2 ** z; r = math.radians(lat); return int(n * (lng + 180) / 360), int(n * (1 - math.asinh(math.tan(r)) / math.pi) / 2)
def box(z, s, w, n, e): (x0, y0), (x1, y1) = at(z, n, w), at(z, s, e); return [(z, x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)]
CITY = {  # latitude, longitude, reach in km
    'SY-DI': [33.513, 36.292, 7], 'SY-RD': [33.571, 36.402, 4], 'SY-HL': [36.202, 37.134, 7], 'SY-HI': [34.732, 36.713, 5],
    'SY-HM': [35.131, 36.757, 4], 'SY-LA': [35.531, 35.79, 4.5], 'SY-TA': [34.889, 35.886, 4], 'SY-ID': [35.93, 36.633, 4],
    'SY-RA': [35.951, 39.009, 4], 'SY-DY': [35.336, 40.146, 4], 'SY-HA': [36.503, 40.748, 4], 'SY-DR': [32.625, 36.106, 4],
    'SY-SU': [32.709, 36.569, 4], 'SY-QU': [33.125, 35.824, 4]}
os.makedirs(OUT, exist_ok=True); os.makedirs(CACHE, exist_ok=True)
def around(lat, lng, km): a, b = km / 110.6, km / (111.3 * math.cos(math.radians(lat))); return lat - a, lng - b, lat + a, lng + b
want = {'country': [t for z in range(5, 9) for t in box(z, 32.2, 35.5, 37.4, 42.5)]}
for code, (lat, lng, km) in CITY.items():
    want[code] = [t for z, r in ((9, 30), (10, 16), (11, 14), (12, 9), (13, max(6, km)), (14, km)) for t in box(z, *around(lat, lng, r))]
print({k: len(v) for k, v in want.items()}, sum(map(len, want.values())))
todo = sorted({t for v in want.values() for t in v}); t0 = time.time()
with cf.ThreadPoolExecutor(6) as p: raw = dict(p.map(get, todo))
print('fetched', len(raw), round(time.time() - t0), 's', sum(map(len, raw.values())) >> 10, 'KB raw'); W, Z = {}, {}
packs = {}
for z, x, y in todo:
    k = 'country' if z < 9 else f'8_{x >> z - 8}_{y >> z - 8}' if z < 12 else f'11_{x >> z - 11}_{y >> z - 11}' if z < 14 else f'12_{x >> 2}_{y >> 2}'
    packs.setdefault(k, {})[f'{z}/{x}/{y}'] = base64.b64encode(gzip.compress(slim(raw[z, x, y], z), 9, mtime=0)).decode()
for f in os.listdir(OUT): os.remove(f'{OUT}/{f}')
for k, d in packs.items(): open(f'{OUT}/{k}.json', 'w').write(json.dumps(d, separators=(',', ':')).replace(',"', ',\n"'))
json.dump(sorted(packs), open(f'{OUT}/index.json', 'w'))
sizes = sorted(((os.path.getsize(f'{OUT}/{k}.json') >> 10, k) for k in packs), reverse=True); print(len(packs), 'packs', sum(x for x, _ in sizes), 'KB; largest', sizes[:8], 'smallest', sizes[-3:])
