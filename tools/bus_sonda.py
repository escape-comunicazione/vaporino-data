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
    print('linee di tipo 0 (tram):', [(r.get('route_id'), r.get('route_short_name'), r.get('route_long_name')) for r in rotte if r.get('route_type') == '0'])
    lido = [r for r in rotte if 'lido' in (r.get('route_long_name', '') + r.get('route_short_name', '')).lower()]
    print(f'linee con "Lido" nel nome: {len(lido)}')
    for r in lido[:15]:
        print('  ', r.get('route_short_name'), '|', r.get('route_long_name'))
    fl = [s for s in fermate if 'lido' in s.get('stop_name', '').lower()]
    print(f'fermate con "Lido" nel nome: {len(fl)}; esempi:', [s['stop_name'] for s in fl[:5]])
    print('linee (nomi brevi):', sorted(r.get('route_short_name', '') for r in rotte)[:60])
    # Indizi dati da un utente: linee con lettere A, B, C, V o 11; fermate tipiche del Lido.
    indizi = {'A', 'B', 'C', 'V', '11'}
    trovate = [r for r in rotte if r.get('route_short_name', '').strip().upper() in indizi]
    print('linee A/B/C/V/11:', [(r['route_short_name'], r.get('route_long_name', '')) for r in trovate])
    nomi = ('malamocco', 'alberoni', 'pellestrina', 'santa maria elisabetta', 'sta maria elisabetta', 'sant\'elena')
    fl2 = [s for s in fermate if any(n in s.get('stop_name', '').lower() for n in nomi)]
    print(f'fermate Malamocco/Alberoni/Pellestrina/S.M. Elisabetta: {len(fl2)}; esempi:', sorted({s['stop_name'] for s in fl2})[:15])
    # Fermate nella zona del Lido (coordinate approssimate).
    zona = [s for s in fermate if 45.36 <= float(s['stop_lat']) <= 45.42 and 12.30 <= float(s['stop_lon']) <= 12.40]
    print(f'fermate nella zona Lido/Malamocco (coordinate): {len(zona)}; esempi:', sorted({s['stop_name'] for s in zona})[:15])
    global VIAGGI_ROWS
    VIAGGI_ROWS = viaggi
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
        # Confronto della parte dopo il prefisso, e della sola parte numerica finale.
        parti = {i.replace('AUT_ACTV_', '', 1) for i in ids}
        statiche = {v['trip_id'].replace('AUT_ACTV_', '', 1) for v in VIAGGI_ROWS}
        num = {p.rsplit('_', 1)[-1] for p in statiche}
        print(f'{nome}: senza prefisso, abbinati {len(parti & statiche)}/{len(parti)}; solo numero finale {len({p.rsplit("_", 1)[-1] for p in parti} & num)}/{len(parti)}')
        print(f'{nome}: esempi senza prefisso {sorted(parti)[:5]}')
        rotte_rt = {p.split('_')[0] for p in parti}
        rotte_st = {p.split('_')[0] for p in statiche}
        print(f'{nome}: prima parte (linea) presente nel GTFS {len(rotte_rt & rotte_st)}/{len(rotte_rt)}: {sorted(rotte_rt)[:10]}')
        if nome == 'tripUpdates':
            # Per ogni numero di corsa, linee statiche che lo usano: serve a trovare una mappatura linea RT -> GTFS.
            per_numero = {}
            for v in VIAGGI_ROWS:
                p = v['trip_id'].replace('AUT_ACTV_', '', 1)
                if '_' in p:
                    r, n = p.split('_', 1)
                    per_numero.setdefault(n, []).append(r)
            coppie = Counter()
            for i in ids:
                p = i.replace('AUT_ACTV_', '', 1)
                if '_' in p:
                    r, n = p.split('_', 1)
                    for rs in per_numero.get(n, []):
                        coppie[(r, rs)] += 1
            print(f'{nome}: coppie (linea RT, linea GTFS) con stesso numero di corsa: {coppie.most_common(15)}')
            print(f'{nome}: linee nel GTFS (prime parti, prime 30): {sorted(rotte_st)[:30]}')
    diagnosi_calendario()


def diagnosi_calendario():
    """Corse del tempo reale per data di partenza, abbinate o no, e periodo di validità dei servizi usati."""
    from google.transit import gtfs_realtime_pb2
    z = zipfile.ZipFile(io.BytesIO(scarica(GTFS)))
    viaggi = tabella(z, 'trips.txt')
    calendari = {c['service_id']: c for c in tabella(z, 'calendar.txt')}
    per_numero = {}
    for v in viaggi:
        per_numero.setdefault(v['trip_id'].replace('AUT_ACTV_', '', 1).split('_', 1)[-1], []).append(v)
    feed = gtfs_realtime_pb2.FeedMessage()
    feed.ParseFromString(scarica(TU))
    abbinate, non, servizi = Counter(), Counter(), Counter()
    for e in feed.entity:
        if not e.HasField('trip_update'):
            continue
        t = e.trip_update.trip
        num = t.trip_id.replace('AUT_ACTV_', '', 1).split('_', 1)[-1]
        data = t.start_date or 'vuota'
        if num in per_numero:
            abbinate[data] += 1
            for v in per_numero[num]:
                servizi[v['service_id']] += 1
        else:
            non[data] += 1
    print('tripUpdates per data di partenza, abbinate:', dict(abbinate))
    print('tripUpdates per data di partenza, non abbinate:', dict(non))
    print('servizi delle corse abbinate (corse, periodo calendar.txt):')
    for sid, n in servizi.most_common(10):
        c = calendari.get(sid, {})
        print(f'  {sid}: {n} corse, periodo {c.get("start_date")}-{c.get("end_date")}')


if __name__ == '__main__':
    sys.exit(main())
