#!/usr/bin/env python3
"""Pontos de pedágio do OpenStreetMap para a opção "sem pedágio" do GPS.

Uso:  python3 -I tools/mkpedagios.py rio-grande-do-sul-latest.osm.pbf web/pedagios.json

Junta as praças (barrier=toll_booth) e os nós das vias com toll=yes. No app, o worker de rotas
marca como pedágio toda aresta do grafo que passa a até 25 m de um desses pontos.
Saída: {"v": data, "p": [x1, y1, x2, y2, ...]} em metros na projeção do mapa.
Dados © colaboradores do OpenStreetMap (ODbL).
"""
import osmium, json, math, sys, time

src, out = sys.argv[1], sys.argv[2]
KX = 111320 * math.cos(math.radians(-29.6)); KY = 110540
geo = lambda lat, lon: (round((lon + 50.8) * KX), round(-(lat + 29.6) * KY))


class H(osmium.SimpleHandler):
    def __init__(s):
        super().__init__(); s.p = set(); s.b = 0

    def node(s, n):
        if n.tags.get('barrier') == 'toll_booth': s.p.add(geo(n.location.lat, n.location.lon)); s.b += 1

    def way(s, w):
        if w.tags.get('toll') != 'yes' or 'highway' not in w.tags: return
        for nd in w.nodes:
            try: s.p.add(geo(nd.location.lat, nd.location.lon))
            except osmium.InvalidLocationError: pass


h = H(); h.apply_file(src, locations=True, idx='flex_mem')
flat = [c for xy in sorted(h.p) for c in xy]
json.dump({'v': time.strftime('%Y%m%d'), 'p': flat}, open(out, 'w'), separators=(',', ':'))
print(out, h.b, 'praças', len(h.p), 'pontos')
