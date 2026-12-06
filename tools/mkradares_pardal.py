"""Gera web/radares.json a partir da base Pardal (radares do Brasil em dados abertos).

Uso:
  curl -L -o pardal-RS.zip https://github.com/murkiriel/pardal/releases/latest/download/pardal-RS.zip
  unzip pardal-RS.zip
  python3 tools/mkradares_pardal.py RS/radares.csv web/radares.json [radares_osm_antigo.json]

A Pardal junta radares de DNIT (PNCV), ANTT, INMETRO, EPTC e OpenStreetMap: fixos, de trecho
(velocidade média) e de avanço de sinal. Licença ODbL 1.0, © colaboradores do OpenStreetMap.
Repositório: https://github.com/murkiriel/pardal

Se já houver um web/radares.json antigo (do OSM, tools/mkradares.py), a direção dos radares
que a Pardal não traz é copiada do radar antigo mais próximo (até 25 m).

Saída: {"v", "attr", "r": [[x, y, limite_kmh_ou_0, direção_graus_ou_-1, tipo], ...]}
tipo: 0 = fixo, 1 = trecho (início do trecho), 2 = avanço de sinal.
"""
import csv, json, math, os, sys, time

LAT0, LON0 = -29.60, -50.80
KX = 111320 * math.cos(math.radians(LAT0)); KY = 110540
KIND = {'FIXED': 0, 'SECTION': 1, 'RED_LIGHT': 2}

src, dst = sys.argv[1], sys.argv[2]
oldf = sys.argv[3] if len(sys.argv) > 3 else dst   # radares antigos do OSM (tools/mkradares.py)
allold = []
if os.path.exists(oldf):
    try: allold = [r for r in json.load(open(oldf))['r'] if len(r) < 5]
    except Exception: allold = []
old = [r for r in allold if r[3] >= 0]
grid = {}
for r in old: grid.setdefault((r[0] // 50, r[1] // 50), []).append(r)

def near_dir(x, y):
    best, bd = -1, 25
    for i in (-1, 0, 1):
        for j in (-1, 0, 1):
            for r in grid.get((x // 50 + i, y // 50 + j), []):
                d = math.hypot(r[0] - x, r[1] - y)
                if d < bd: best, bd = r[3], d
    return best

out, srcs, every = [], {}, {}
for row in csv.DictReader(open(src, encoding='utf-8')):
    ex = round((float(row['lng']) - LON0) * KX); ey = round(-(float(row['lat']) - LAT0) * KY)
    every.setdefault((ex // 50, ey // 50), []).append((ex, ey))
    if row.get('active', '1') != '1': continue
    k = KIND.get(row['kind'])
    if k is None: continue
    lat, lon = float(row['lat']), float(row['lng'])
    x = round((lon - LON0) * KX); y = round(-(lat - LAT0) * KY)
    try: lim = int(float(row['limit_kmh'] or 0))
    except ValueError: lim = 0
    if not 10 <= lim <= 130: lim = 0
    try: dr = int(float(row['direction_deg'])) % 360 if row.get('direction_deg') else -1
    except ValueError: dr = -1
    if dr < 0: dr = near_dir(x, y)
    out.append([x, y, lim, dr, k])
    srcs[row['source']] = srcs.get(row['source'], 0) + 1

# radares do OSM antigo que a Pardal não conhece (nem como desativados) continuam
def known(x, y):
    for i in (-1, 0, 1):
        for j in (-1, 0, 1):
            for (px, py) in every.get((x // 50 + i, y // 50 + j), []):
                if math.hypot(px - x, py - y) < 40: return True
    return False
extra = [[r[0], r[1], r[2], r[3], 0] for r in allold if not known(r[0], r[1])]
out += extra; srcs['OSM antigo'] = len(extra)
seen, res = set(), []
for r in out:
    key = (r[0] // 15, r[1] // 15, r[3])
    if key in seen: continue
    seen.add(key); res.append(r)

json.dump({'v': time.strftime('%Y%m%d'),
           'attr': 'Pardal (DNIT, ANTT, INMETRO, EPTC, OSM) · © colaboradores do OpenStreetMap (ODbL)',
           'r': res}, open(dst, 'w'), separators=(',', ':'))
print(len(res), 'radares;', sum(1 for r in res if r[2]), 'com limite;', sum(1 for r in res if r[3] >= 0), 'com direção;',
      'tipos', {n: sum(1 for r in res if r[4] == k) for n, k in KIND.items()}, 'fontes', srcs)
