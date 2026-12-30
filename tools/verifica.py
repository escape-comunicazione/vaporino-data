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
            c['corse presenti nel GTFS'] += item.trip.trip_id in trip_ids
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
