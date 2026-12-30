"""Verifica i feed ACTV Navigazione: contenuto del GTFS e corrispondenza col tempo reale. Scrive report.txt."""
import collections, csv, datetime, io, time, urllib.request, zipfile

from google.transit import gtfs_realtime_pb2

STATIC = 'https://actv.avmspa.it/sites/default/files/attachments/opendata/navigazione/actv_nav.zip'
RT = 'https://tpl.actv.it/nav/GTFSRT/'
out = []


def log(*a):
    out.append(' '.join(str(x) for x in a))
    print(out[-1], flush=True)


def get(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'vaporino-data'})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def main():
    log('Verifica del', datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d %H:%M UTC'))
    z = zipfile.ZipFile(io.BytesIO(get(STATIC)))
    log('\n== GTFS statico ==')
    for i in z.infolist():
        log(f'{i.filename}: {i.file_size} byte')

    def rows(name):
        if name not in z.namelist():
            return []
        with z.open(name) as f:
            return list(csv.DictReader(io.TextIOWrapper(f, 'utf-8-sig')))

    routes, trips, stops = rows('routes.txt'), rows('trips.txt'), rows('stops.txt')
    log('agenzie:', [a.get('agency_name') for a in rows('agency.txt')])
    log('linee:', len(routes), [r.get('route_short_name') for r in routes])
    log('fermate:', len(stops), '| corse:', len(trips), '| orari:', len(rows('stop_times.txt')))
    log('corse con shape_id:', sum(1 for t in trips if t.get('shape_id')), '| punti shapes:', len(rows('shapes.txt')))
    cal, dates = rows('calendar.txt'), rows('calendar_dates.txt')
    log('calendar:', len(cal), '| calendar_dates:', len(dates))
    days = [d['date'] for d in dates] + [c[k] for c in cal for k in ('start_date', 'end_date')]
    if days:
        log('validità:', min(days), '-', max(days))
    log('feed_info:', rows('feed_info.txt'))

    trip_ids, stop_ids = {t['trip_id'] for t in trips}, {s['stop_id'] for s in stops}
    by_id = {t['trip_id']: t for t in trips}
    start, at = {}, collections.defaultdict(set)
    for st in rows('stop_times.txt'):
        k = (st['trip_id'], int(st['stop_sequence']))
        at[st['trip_id']].add((st['stop_id'], st['departure_time']))
        if st['trip_id'] not in start or k[1] < start[st['trip_id']][0]:
            start[st['trip_id']] = (k[1], st['departure_time'])
    log('\n== Campioni ==')
    log('trip_id statici:', [t['trip_id'] for t in trips[:8]])
    log('route_id statici:', [r['route_id'] for r in routes])
    log('colonne trips:', list(trips[0]) if trips else [])
    # servizi attivi oggi
    today = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=1))).strftime('%Y%m%d')
    wd = datetime.datetime.strptime(today, '%Y%m%d').strftime('%A').lower()
    active = {c['service_id'] for c in cal if c['start_date'] <= today <= c['end_date'] and c[wd] == '1'}
    for d in dates:
        if d['date'] == today:
            (active.add if d['exception_type'] == '1' else active.discard)(d['service_id'])
    key = collections.defaultdict(list)
    for t in trips:
        if t['service_id'] in active and t['trip_id'] in start:
            key[(t['route_id'], start[t['trip_id']][1])].append(t['trip_id'])
    log('servizi attivi oggi:', sorted(active), '| corse attive:', sum(len(v) for v in key.values()))
    for name in ('tripUpdates', 'vehiclePositions'):
        log(f'\n== Tempo reale: {name} ==')
        try:
            feed = gtfs_realtime_pb2.FeedMessage()
            feed.ParseFromString(get(RT + name))
        except Exception as e:
            log('errore:', type(e).__name__, e)
            continue
        log('entità:', len(feed.entity), '| età del feed (s):', int(time.time() - feed.header.timestamp))
        c = collections.Counter()
        for e in feed.entity:
            item = e.trip_update if name == 'tripUpdates' else e.vehicle
            c['corse'] += 1
            tid = item.trip.trip_id
            c['corse presenti nel GTFS'] += tid in trip_ids
            tail = tid.split('_')[-1]
            nav = tid.replace('AUT_', 'NAV_', 1)
            c['senza trip_id (mezzo fuori corsa)'] += not tid
            c['con AUT_->NAV_: presente nel GTFS'] += nav in trip_ids
            if nav in trip_ids and name == 'vehiclePositions':
                c['...stessa linea'] += by_id[nav]['route_id'] == item.trip.route_id
                c['...stessa partenza'] += start.get(nav, (0, ''))[1] == item.trip.start_time
                c['...stessa fermata/sequenza'] += any(s == item.stop_id for s, _ in at[nav])
            if nav in trip_ids and name == 'tripUpdates':
                c['...previsioni su fermate della corsa'] += sum(u.stop_id in {s for s, _ in at[nav]} for u in item.stop_time_update)
            c['ultimo numero = trip_id statico'] += tail in trip_ids
            if name == 'vehiclePositions':
                m = key.get((item.trip.route_id, item.trip.start_time), [])
                c['route+partenza: una sola corsa'] += len(m) == 1
                c['route+partenza: piu corse'] += len(m) > 1
                c['route+partenza: nessuna'] += not m
                if c['corse'] <= 8:
                    log('rt', tid, item.trip.route_id, item.trip.direction_id, item.trip.start_time, 'stop', item.stop_id, 'seq', item.current_stop_sequence,
                        '-> candidate', m[:4], 'statico[numero]', by_id.get(tail, {}).get('route_id'), start.get(tail))
            if name == 'tripUpdates':
                for u in item.stop_time_update:
                    c['previsioni'] += 1
                    c['previsioni con stop_id nel GTFS'] += u.stop_id in stop_ids
                    c['con orario assoluto'] += bool(u.arrival.time or u.departure.time)
                    c['con ritardo'] += u.arrival.HasField('delay') or u.departure.HasField('delay')
        log(dict(c))
        if feed.entity:
            log('esempio:', str(feed.entity[0])[:900])


try:
    main()
except Exception as e:
    log('errore:', type(e).__name__, e)
finally:
    open('report.txt', 'w', encoding='utf-8').write('\n'.join(out) + '\n')
