#!/usr/bin/env python3
"""Punti di interesse di Venezia da OpenStreetMap: scrive data/punti.json.

Uso:
  python tools/punti.py FILE.osm.pbf [--out data/punti.json]

Solo elementi con nome e con una di queste categorie:
  museo (tourism=museum|gallery), luogo di culto (amenity=place_of_worship), ponte (man_made=bridge), negozio (shop),
  hotel (tourism=hotel), ospedale (amenity=hospital).
Le fermate dei vaporetti non si prendono da qui: sono in fermate.json (ACTV). Le fermate OSM includono anche i bus.
Per le vie (ponti, edifici) la posizione è il centro dei nodi.

Formato: generato, fonte, categorie (lista), punti: [nome, indice_categoria, lat, lon].
Dati © OpenStreetMap contributors, licenza ODbL.
"""
import argparse, datetime, json, math, os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', 'data', 'punti.json')
CATEGORIE = ['museo', 'luogo di culto', 'ponte', 'negozio', 'hotel', 'ospedale']


def categoria(tags):
    if not tags.get('name'):
        return None
    if tags.get('tourism') in ('museum', 'gallery'):
        return 'museo'
    if tags.get('amenity') == 'place_of_worship':
        return 'luogo di culto'
    if tags.get('man_made') == 'bridge':
        return 'ponte'
    if 'shop' in tags:
        return 'negozio'
    if tags.get('tourism') == 'hotel':
        return 'hotel'
    if tags.get('amenity') == 'hospital':
        return 'ospedale'
    return None


def leggi(file):
    import osmium

    class Punti(osmium.SimpleHandler):
        def __init__(self):
            super().__init__()
            self.trovati = []  # (nome, categoria, lat, lon)

        def _aggiungi(self, tags, lat, lon):
            cat = categoria(tags)
            if cat:
                self.trovati.append((tags['name'].strip(), cat, lat, lon))

        def node(self, n):
            if n.tags and n.location.valid():
                self._aggiungi(n.tags, n.location.lat, n.location.lon)

        def way(self, w):
            if not w.tags or not categoria(w.tags):
                return
            pts = []
            for n in w.nodes:
                try:
                    if n.location.valid():
                        pts.append((n.location.lat, n.location.lon))
                except Exception:
                    pass
            if pts:
                la = sum(p[0] for p in pts) / len(pts)
                lo = sum(p[1] for p in pts) / len(pts)
                self._aggiungi(w.tags, la, lo)

    h = Punti()
    h.apply_file(file, locations=True)
    return h.trovati


def scrivi(trovati, out):
    trovati = sorted(set((n, c, round(la, 5), round(lo, 5)) for n, c, la, lo in trovati))
    dati = {'generato': datetime.date.today().isoformat(),
            'fonte': '© OpenStreetMap contributors (ODbL)',
            'categorie': CATEGORIE,
            'punti': [[n, CATEGORIE.index(c), la, lo] for n, c, la, lo in trovati]}
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, 'w', encoding='utf-8') as f:
        json.dump(dati, f, ensure_ascii=False, separators=(',', ':'))
    conta = {c: sum(1 for p in dati['punti'] if CATEGORIE[p[1]] == c) for c in CATEGORIE}
    print(f'punti {len(trovati)} | {conta} | generato {dati["generato"]}')


def main():
    p = argparse.ArgumentParser()
    p.add_argument('file')
    p.add_argument('--out', default=OUT)
    a = p.parse_args()
    trovati = leggi(a.file)
    if not trovati:
        raise SystemExit('nessun punto: controlla l\'estratto')
    scrivi(trovati, a.out)


if __name__ == '__main__':
    main()
