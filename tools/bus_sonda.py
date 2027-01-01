#!/usr/bin/env python3
"""Controllo manuale dei bus ACTV: GTFS automobilistico e feed tempo reale dei bus.
Stampa solo conteggi ed esempi. Non scrive file nel repo."""
import csv, io, sys, urllib.request, zipfile
from collections import Counter

GTFS = 'https://actv.avmspa.it/sites/default/files/attachments/opendata/automobilistico/actv_aut.zip'
TU = 'https://tpl.actv.it/aut/GTFSRT/tripUpdates'
VP = 'https://tpl.actv.it/aut/GTFSRT/vehiclePositions'


def scarica(url):
    with urllib.request.urlopen(url, timeout=120) as r:
        return r.read()


def tabella(z, nome):
    with z.open(nome) as f:
        return list(csv.DictReader(io.TextIOWrapper(f, encoding='utf-8-sig')))


def statico():
    z = zipfile.ZipFile(io.BytesIO(scarica(GTFS)))
    print('file nello zip:', sorted(z.namelist()))
    rotte = tabella(z, 'routes.txt')
    viaggi = tabella(z, 'trips.txt')
    fermate = tabella(z, 'stops.txt')
    print(f'linee {len(rotte)} | corse {len(viaggi)} | fermate {len(fermate)}')
    print('tipi di linea:', Counter(r.get('route_type') for r in rotte))
    lido = [r for r in rotte if 'lido' in (r.get('route_long_name', '') + r.get('route_short_name', '')).lower()]
    print(f'linee con "Lido" nel nome: {len(lido)}')
    for r in lido[:15]:
        print('  ', r.get('route_short_name'), '|', r.get('route_long_name'))
    fl = [s for s in fermate if 'lido' in s.get('stop_name', '').lower()]
    print(f'fermate con "Lido" nel nome: {len(fl)}; esempi:', [s['stop_name'] for s in fl[:5]])
    print('linee (nomi brevi):', sorted(r.get('route_short_name', '') for r in rotte)[:60])
    return {v.get('trip_id') for v in viaggi}


def tempo_reale(url, nome):
    from google.transit import gtfs_realtime_pb2
    msg = gtfs_realtime_pb2.FeedMessage()
    msg.ParseFromString(scarica(url))
    ent = msg.entity
    print(f'{nome}: entità {len(ent)}, intestazione versione {msg.header.gtfs_realtime_version}')
    ids = []
    for e in ent:
        if e.HasField('trip_update'):
            ids.append(e.trip_update.trip.trip_id)
        elif e.HasField('vehicle'):
            ids.append(e.vehicle.trip.trip_id)
    print(f'  trip_id distinti: {len(set(ids))}; esempi: {sorted(set(ids))[:4]}')
    return set(ids)


def main():
    viaggi = statico()
    rt = tempo_reale(TU, 'tripUpdates bus')
    vp = tempo_reale(VP, 'vehiclePositions bus')
    print('esempi di trip_id statici:', sorted(viaggi)[:4])
    for nome, ids in [('tripUpdates', rt), ('vehiclePositions', vp)]:
        diretti = len(ids & viaggi)
        senza_prefisso = len({i.replace('AUT_', 'NAV_', 1) for i in ids} & viaggi)
        print(f'{nome}: abbinati diretti {diretti}/{len(ids)}; con AUT_->NAV_ {senza_prefisso}/{len(ids)}')


if __name__ == '__main__':
    sys.exit(main())
