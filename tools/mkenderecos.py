#!/usr/bin/env python3
"""Endereços com número (addr:street + addr:housenumber) do OpenStreetMap para a busca do GPS.

Uso:  python3 -I tools/mkenderecos.py rio-grande-do-sul-latest.osm.pbf web/enderecos.json

Saída (JSON compacto, vai junto do APK):
  {"v": data, "s": [nome da rua, ...], "a": [[n1, x1, y1, n2, x2, y2, ...], ...]}
  a[i] são os endereços da rua s[i]: número (só a parte inteira) e posição em metros na
  mesma projeção do mapa (origem -29.6, -50.8; y para o sul). Prédios e lotes entram pelo
  centro dos seus pontos. Dados © colaboradores do OpenStreetMap (ODbL).
"""
import osmium, json, math, re, sys, time, collections

src, out = sys.argv[1], sys.argv[2]
KX = 111320 * math.cos(math.radians(-29.6)); KY = 110540
geo = lambda lat, lon: (round((lon + 50.8) * KX), round(-(lat + 29.6) * KY))
NUM = re.compile(r'^\s*(\d{1,5})')


class H(osmium.SimpleHandler):
    def __init__(s):
        super().__init__(); s.by = collections.defaultdict(dict)

    def add(s, t, lat, lon):
        st = t.get('addr:street', '').strip(); m = NUM.match(t.get('addr:housenumber', ''))
        if not st or not m: return
        n = int(m.group(1))
        if n <= 0: return
        x, y = geo(lat, lon)
        s.by[st].setdefault((n, x // 25, y // 25), (n, x, y))  # tira repetidos (nó + prédio no mesmo lugar)

    def node(s, n):
        if 'addr:housenumber' in n.tags: s.add(n.tags, n.location.lat, n.location.lon)

    def way(s, w):
        if 'addr:housenumber' not in w.tags: return
        la = lo = k = 0
        for nd in w.nodes:
            try: la += nd.location.lat; lo += nd.location.lon; k += 1
            except osmium.InvalidLocationError: pass
        if k: s.add(w.tags, la / k, lo / k)


t0 = time.time(); h = H(); h.apply_file(src, locations=True, idx='flex_mem')
names = sorted(h.by); A = []
for nm in names:
    f = []
    for n, x, y in sorted(h.by[nm].values()): f += [n, x, y]
    A.append(f)
json.dump({'v': time.strftime('%Y%m%d'), 's': names, 'a': A}, open(out, 'w'), ensure_ascii=False, separators=(',', ':'))
print(out, len(names), 'ruas', sum(len(a) // 3 for a in A), 'endereços', round(time.time() - t0), 's')
