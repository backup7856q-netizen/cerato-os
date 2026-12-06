"""Alertas do GPS (estilo Waze) tirados do OpenStreetMap do RS.

Uso:  python3 -I tools/mkalertas.py rio-grande-do-sul-latest.osm.pbf web/alertas.json
(dados © colaboradores do OpenStreetMap, ODbL)

Saída (coordenadas na mesma projeção do mapa: metros, origem -29.6/-50.8, x leste, y sul):
  p  praças de pedágio (barrier=toll_booth): [x,y, ...]
  b  lombadas, tachões e faixas elevadas: [x,y, x,y, ...]
  f  postos de combustível: [x,y,iNome, ...]   n = nomes (bandeira ou nome)
  c  faixas de pedestre (highway=crossing / crossing=*): [x,y, ...]
  s  placas de PARE (highway=stop): [x,y, ...]
  t  semáforos (highway=traffic_signals): [x,y, ...]
  r  rotatórias: [cx,cy,raio,n, x1,y1,...xn,yn, ...] (centro, raio do anel e os pontos de saída)
  l  faixas de rodagem antes dos cruzamentos: [x,y,rumoGraus,iFaixas, ...]  ls = textos turn:lanes
     (x,y = ponto onde a via chega no cruzamento; rumo = direção de chegada, 0 = norte, horário)
"""
import osmium, math, json, sys

LAT0, LON0 = -29.60, -50.80
KX = 111320 * math.cos(math.radians(LAT0)); KY = 110540
def P(lon, lat): return (round((lon - LON0) * KX), round(-(lat - LAT0) * KY))
BUMP = {'bump', 'hump', 'table', 'cushion', 'yes', 'speed_bump', 'speed_hump', 'dip'}
HW = {'motorway','motorway_link','trunk','trunk_link','primary','primary_link','secondary','secondary_link',
      'tertiary','tertiary_link','residential','unclassified','living_street','road'}

def rumo(a, b):  # a->b em graus, 0 = norte (y do mapa cresce para o sul)
    return round(math.degrees(math.atan2(b[0] - a[0], -(b[1] - a[1]))) % 360)

class H(osmium.SimpleHandler):
    def __init__(s):
        super().__init__(); s.b = []; s.f = []; s.n = ['']; s.ni = {'': 0}; s.l = []; s.ls = []; s.lsi = {}; s.p = []; s.c = []; s.s = []; s.t = []
    def nome(s, t):
        v = (t.get('brand') or t.get('name') or t.get('operator') or '').strip()[:28]
        if v not in s.ni: s.ni[v] = len(s.n); s.n.append(v)
        return s.ni[v]
    def node(s, n):
        t = n.tags
        if not n.location.valid(): return
        if t.get('traffic_calming') in BUMP or t.get('highway') == 'speed_bump':
            s.b += P(n.location.lon, n.location.lat)
        if t.get('barrier') == 'toll_booth': s.p += P(n.location.lon, n.location.lat)
        hw = t.get('highway')
        if hw == 'crossing' or (t.get('crossing') not in (None, 'no') and t.get('railway') is None and hw != 'traffic_signals'):
            s.c += P(n.location.lon, n.location.lat)
        if hw == 'stop': s.s += P(n.location.lon, n.location.lat)
        if hw == 'traffic_signals': s.t += P(n.location.lon, n.location.lat)
        if t.get('amenity') == 'fuel':
            s.f += list(P(n.location.lon, n.location.lat)) + [s.nome(t)]
    def lanes(s, txt):
        txt = txt.strip()[:80]
        if txt not in s.lsi: s.lsi[txt] = len(s.ls); s.ls.append(txt)
        return s.lsi[txt]
    def way(s, w):
        t = w.tags
        try: pts = [P(nd.lon, nd.lat) for nd in w.nodes if nd.location.valid()]
        except Exception: return
        if len(pts) < 2: return
        if t.get('amenity') == 'fuel':
            x = sum(p[0] for p in pts) // len(pts); y = sum(p[1] for p in pts) // len(pts)
            s.f += [x, y, s.nome(t)]; return
        if t.get('highway') not in HW: return
        ow = t.get('oneway')
        fw = t.get('turn:lanes:forward') or (t.get('turn:lanes') if ow in ('yes', '1', 'true') or t.get('highway') in ('motorway','motorway_link','trunk_link','primary_link') or t.get('junction') == 'roundabout' else None)
        bw = t.get('turn:lanes:backward') or (t.get('turn:lanes') if ow == '-1' else None)
        if ow == '-1': fw, bw = None, bw
        def add(p_end, p_prev, txt):
            # só vale se houver ao menos uma seta diferente de "reto"
            if not txt or all(x in ('', 'none', 'through') for x in txt.replace(';', '|').split('|')): return
            s.l += [p_end[0], p_end[1], rumo(p_prev, p_end), s.lanes(txt)]
        if fw: add(pts[-1], pts[-2], fw)
        if bw: add(pts[0], pts[1], bw)

class RB(osmium.SimpleHandler):
    # anéis das rotatórias
    def __init__(s): super().__init__(); s.rings = []; s.nodes = {}
    def way(s, w):
        t = w.tags
        if t.get('junction') not in ('roundabout', 'circular') or t.get('highway') not in HW: return
        try: pts = [(nd.ref, P(nd.lon, nd.lat)) for nd in w.nodes if nd.location.valid()]
        except Exception: return
        if len(pts) < 3: return
        k = len(s.rings); s.rings.append(pts)
        for ref, _ in pts: s.nodes[ref] = k
class EX(osmium.SimpleHandler):
    # saídas: vias (não do anel) que tocam um nó do anel; mão única que só ENTRA no anel não conta
    def __init__(s, nodes): super().__init__(); s.N = nodes; s.ex = {}
    def way(s, w):
        t = w.tags
        if t.get('highway') not in HW or t.get('junction') in ('roundabout', 'circular'): return
        refs = [nd.ref for nd in w.nodes]; ow = t.get('oneway') in ('yes', '1', 'true') or t.get('highway') in ('motorway', 'motorway_link')
        for i, r in enumerate(refs):
            if r not in s.N: continue
            if ow and i == len(refs) - 1: continue      # mão única chegando no anel: é entrada, não saída
            if t.get('oneway') == '-1' and i == 0: continue
            s.ex.setdefault(s.N[r], set()).add(r)
rb = RB(); rb.apply_file(sys.argv[1], locations=True, idx='flex_mem')
# uma rotatória costuma vir em vários pedaços de via: junta os pedaços que dividem nós num anel só
par = list(range(len(rb.rings)))
def fd(i):
    while par[i] != i: par[i] = par[par[i]]; i = par[i]
    return i
seen = {}
for k, pts in enumerate(rb.rings):
    for ref, _ in pts:
        if ref in seen: par[fd(k)] = fd(seen[ref])
        else: seen[ref] = k
grp = {}
for k, pts in enumerate(rb.rings): grp.setdefault(fd(k), {}).update({ref: p for ref, p in pts})
rb.rings = [list(g.items()) for g in grp.values()]
rb.nodes = {ref: k for k, pts in enumerate(rb.rings) for ref, _ in pts}
ex = EX(rb.nodes); ex.apply_file(sys.argv[1])
R = []   # por rotatória: [cx, cy, raio, nº de saídas, x1,y1, x2,y2, ...]
for k, pts in enumerate(rb.rings):
    xs = [p[1][0] for p in pts]; ys = [p[1][1] for p in pts]
    cx = round(sum(xs) / len(xs)); cy = round(sum(ys) / len(ys)); rad = round(max(((x - cx) ** 2 + (y - cy) ** 2) ** 0.5 for x, y in zip(xs, ys)))
    if rad > 120: continue
    pos = {ref: p for ref, p in pts}; e = [pos[r] for r in ex.ex.get(k, ()) if r in pos]
    if len(e) < 2: continue
    R += [cx, cy, rad, len(e)] + [v for p in e for v in p]
h = H(); h.apply_file(sys.argv[1], locations=True, idx='flex_mem')
json.dump({'v': 1, 'attr': '© colaboradores do OpenStreetMap (ODbL)', 'b': h.b, 'p': h.p, 'f': h.f, 'n': h.n, 'l': h.l, 'ls': h.ls, 'c': h.c, 's': h.s, 't': h.t, 'r': R},
          open(sys.argv[2], 'w'), separators=(',', ':'), ensure_ascii=False)
print('pedágios', len(h.p) // 2, 'lombadas', len(h.b) // 2, 'postos', len(h.f) // 3, 'faixas', len(h.l) // 4, 'textos', len(h.ls), 'faixas de pedestre', len(h.c) // 2, 'pare', len(h.s) // 2, 'semáforos', len(h.t) // 2, 'rotatórias', len(rb.rings))
