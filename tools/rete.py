#!/usr/bin/env python3
"""Rete pedonale di Venezia da OpenStreetMap: scrive data/pedonale.json.

Uso:
  python tools/rete.py FILE.osm.pbf        costruisce il file
  python tools/rete.py --serve [GIORNI]    stampa "si" se il file manca o ha più di GIORNI giorni (90), "no" altrimenti

Formato: generato (data), nodi (lat, lon, lat, lon...), archi (a, b, metri, ...) con indici nei nodi.
Dati © OpenStreetMap contributors, licenza ODbL.
"""
import argparse, datetime, json, math, os
from collections import Counter

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'pedonale.json')
VIE = {'footway', 'path', 'pedestrian', 'steps', 'living_street', 'residential', 'service', 'unclassified',
       'tertiary', 'track', 'corridor', 'bridleway', 'road', 'cycleway', 'secondary', 'primary'}
PERMESSO = ('yes', 'designated', 'permissive')


def a_piedi(tags):
    if tags.get('highway') not in VIE:
        return False
    if tags.get('foot') in ('no', 'private'):
        return False
    if tags.get('access') in ('no', 'private') and tags.get('foot') not in PERMESSO:
        return False
    return True


def metri(a, b):
    la1, lo1 = map(math.radians, a)
    la2, lo2 = map(math.radians, b)
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371000 * math.asin(math.sqrt(h))


def leggi(file):
    import osmium

    class Vie(osmium.SimpleHandler):
        def __init__(self):
            super().__init__()
            self.vie = []

        def way(self, w):
            if not a_piedi(w.tags) or len(w.nodes) < 2:
                return
            try:
                self.vie.append([(n.ref, n.lat, n.lon) for n in w.nodes])
            except osmium.InvalidLocationError:
                pass  # way che esce dall'estratto: si salta

    h = Vie()
    h.apply_file(file, locations=True)
    return h.vie


def costruisci(vie):
    # I nodi chiave sono estremi di via o incroci: tra due chiavi c'è un solo arco.
    uso = Counter()
    for v in vie:
        uso.update(r for r, _, _ in v)
    chiave = set()
    for v in vie:
        chiave.add(v[0][0])
        chiave.add(v[-1][0])
        chiave.update(r for r, _, _ in v if uso[r] > 1)
    idx, lat, lon, archi = {}, [], [], []

    def nodo(r, la, lo):
        if r not in idx:
            idx[r] = len(lat)
            lat.append(round(la, 5))
            lon.append(round(lo, 5))
        return idx[r]

    for v in vie:
        cur, acc, pp = None, 0.0, None
        for r, la, lo in v:
            if pp is not None:
                acc += metri(pp, (la, lo))
            pp = (la, lo)
            if r in chiave:
                b = nodo(r, la, lo)
                if cur is not None and b != cur and acc > 0:
                    archi.append((cur, b, round(acc, 1)))
                cur, acc = b, 0.0
    return lat, lon, archi


def scrivi(lat, lon, archi, out):
    dati = {'generato': datetime.date.today().isoformat(),
            'fonte': '© OpenStreetMap contributors (ODbL)',
            'nodi': [x for p in zip(lat, lon) for x in p],
            'archi': [x for e in archi for x in e]}
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, 'w', encoding='utf-8') as f:
        json.dump(dati, f, separators=(',', ':'))
    print(f'nodi {len(lat)} | archi {len(archi)} | generato {dati["generato"]}')


def serve(out, giorni):
    try:
        eta = (datetime.date.today() - datetime.date.fromisoformat(json.load(open(out))['generato'])).days
    except (OSError, ValueError, KeyError):
        return True
    return eta > giorni


def main():
    p = argparse.ArgumentParser()
    p.add_argument('file', nargs='?')
    p.add_argument('--serve', nargs='?', const=90, type=int, metavar='GIORNI')
    p.add_argument('--out', default=OUT)
    a = p.parse_args()
    if a.serve is not None:
        print('si' if serve(a.out, a.serve) else 'no')
        return
    if not a.file:
        p.error('serve il file OSM')
    lat, lon, archi = costruisci(leggi(a.file))
    if len(lat) < 2 or not archi:
        raise SystemExit('rete vuota: controlla l\'estratto')
    scrivi(lat, lon, archi, a.out)


if __name__ == '__main__':
    main()
